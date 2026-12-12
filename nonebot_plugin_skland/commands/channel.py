"""罗德岛动态频道命令。"""

from pathlib import PurePosixPath
from urllib.parse import urlsplit

from nonebot.exception import ActionFailed
from nonebot_plugin_user import UserSession
from nonebot_plugin_alconna import UniMessage
from nonebot_plugin_argot import Argot, ArgotEvent
from nonebot_plugin_orm import async_scoped_session
from nonebot_plugin_alconna.uniseg import SerializeFailed

from ..config import config
from ..exception import SklandException
from ..render import render_ark_channel
from .selection import check_user_character
from ..schemas.arknights.channel import ArkChannelView
from ..matcher import CHANNEL_AUDIO_ARGOT, CHANNEL_ILLUSTRATIONS_ARGOT
from ..utils.message import send_reaction, send_paged_images, send_request_error
from ..api import get_ark_channel, download_ark_channel_audio, resolve_ark_channel_illustrations


async def channel_handler(
    user_session: UserSession,
    session: async_scoped_session,
    *,
    page_index: int | None = None,
    show_all: bool = False,
    post_index: int | None = None,
    favored: bool = False,
    role_index: int | None = None,
) -> None:
    if page_index is not None and page_index < 1:
        await UniMessage("动态频道页码必须从 1 开始").send(at_sender=True)
        return
    if post_index is not None and post_index < 1:
        await UniMessage("动态编号必须从 1 开始").send(at_sender=True)
        return
    if sum((page_index is not None, show_all, post_index is not None)) > 1:
        await UniMessage("-a、-p、-i 只能选一个").send(at_sender=True)
        return
    selected = await check_user_character(
        user_session.user_id, user_session, session, app_code="arknights", role_index=role_index
    )
    if selected is None:
        return
    account, role = selected
    access_token, uid = account.access_token, role.uid
    await session.rollback()
    if not access_token:
        await UniMessage("当前角色所属账号未保存 token，请使用 token 或扫码更新该账号").send(at_sender=True)
        return

    source_page = None if show_all or post_index is not None else (page_index or 1)
    send_reaction(user_session, "processing")
    try:
        data = await get_ark_channel(
            uid=uid,
            access_token=access_token,
            page_index=source_page,
            favored=favored,
            post_index=post_index,
        )
    except SklandException as error:
        send_reaction(user_session, "fail")
        await send_request_error(error)
        return
    if data is None:
        message = (
            f"当前频道列表没有编号 #{post_index} 的动态"
            if post_index is not None
            else f"当前频道列表没有第 {source_page} 页"
        )
        await UniMessage(message).send(at_sender=True)
        return

    page, emojis, offset = data
    view = ArkChannelView.from_page(
        page, emojis, page_index=source_page, favored=favored, offset=offset, detail=post_index is not None
    )
    if show_all:
        await send_paged_images(
            [await render_ark_channel(sheet) for sheet in view.full_list_pages()],
            platform=user_session.platform,
            bot_id=user_session.session.self_id,
            title="罗德岛动态频道",
            forward_single=True,
        )
    else:
        await _send_channel_page(view)
    send_reaction(user_session, "done")


async def _send_channel_page(view: ArkChannelView) -> None:
    message = UniMessage.image(raw=await render_ark_channel(view))
    if view.detail:
        post = view.posts[0]
        message.append(
            Argot(
                CHANNEL_ILLUSTRATIONS_ARGOT,
                command="img",
                expired_at=config.argot_expire,
                extra={"sources": [illustration.source_url for illustration in post.illustrations]},
            )
        )
        if post.audio_url:
            message.append(
                Argot(
                    CHANNEL_AUDIO_ARGOT,
                    command="audio",
                    expired_at=config.argot_expire,
                    extra={"source": post.audio_url},
                )
            )
    await message.send(reply_to=True)


async def send_channel_illustrations(event: ArgotEvent) -> None:
    sources = event.extra["sources"]
    if not sources:
        await event.target.send("这条动态没有插图")
        return

    unavailable = 0
    for url in await resolve_ark_channel_illustrations(sources):
        if url is None:
            unavailable += 1
            continue
        name = PurePosixPath(urlsplit(url).path).name
        await event.target.send(UniMessage.image(url=url, name=name), fallback=False)
    if unavailable:
        await event.target.send(f"有 {unavailable} 张插图暂时无法发送")


async def send_channel_audio(event: ArgotEvent) -> None:
    audio = await download_ark_channel_audio(event.extra["source"])
    if audio is None:
        await event.target.send("这条动态的音频暂时无法获取")
        return
    try:
        await event.target.send(UniMessage.audio(raw=audio, mimetype="audio/mpeg", name="频道音频.mp3"), fallback=False)
    except (ActionFailed, SerializeFailed):
        await event.target.send("当前平台无法发送这条音频")
