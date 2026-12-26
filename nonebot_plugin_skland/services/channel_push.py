"""罗德岛动态频道的公开推送图和主动消息。"""

from typing import cast
from dataclasses import dataclass
from collections.abc import Iterator, Sequence

from nonebot import logger, get_bot
from nonebot_plugin_argot import Argot
from nonebot_plugin_alconna import UniMessage
from nonebot_plugin_alconna.uniseg import Target
from nonebot_plugin_argot.data_source import add_argot_from_hook

from ..config import config
from ..render import render_ark_channel
from ..utils.message import FORWARD_IMAGE_LIMIT, image_forward
from ..matcher import CHANNEL_AUDIO_ARGOT, CHANNEL_ILLUSTRATIONS_ARGOT
from ..schemas.arknights.channel import (
    ARK_CHANNEL_PAGE_SIZE,
    ArkChannelPage,
    ArkChannelView,
    ArkChannelEmojis,
    ArkChannelPostView,
)


@dataclass(frozen=True, slots=True)
class ChannelPushPage:
    image: bytes
    post_ids: tuple[str, ...]
    argots: tuple[Argot, ...] = ()
    # Retain the original numbering even when the last QQ forward has just one node.
    page_index: int = 1
    page_count: int = 1


def channel_detail_argots(post: ArkChannelPostView) -> Iterator[Argot]:
    yield Argot(
        CHANNEL_ILLUSTRATIONS_ARGOT,
        command="img",
        expired_at=config.argot_expire,
        extra={"sources": [illustration.source_url for illustration in post.illustrations]},
    )
    if post.audio_url:
        yield Argot(
            CHANNEL_AUDIO_ARGOT,
            command="audio",
            expired_at=config.argot_expire,
            extra={"source": post.audio_url},
        )


async def render_channel_push(page: ArkChannelPage, emojis: ArkChannelEmojis) -> list[ChannelPushPage]:
    count = len(page.posts)
    view = ArkChannelView.from_page(page, emojis, page_index=None, favored=False, detail=count == 1, push=True)
    page_count = (count + ARK_CHANNEL_PAGE_SIZE - 1) // ARK_CHANNEL_PAGE_SIZE
    post_ids = (cast(str, post.id) for post in page.posts)
    sheets = (view,) if view.detail else view.full_list_pages()
    return [
        ChannelPushPage(
            image=await render_ark_channel(sheet),
            post_ids=tuple(next(post_ids) for _ in sheet.posts),
            argots=tuple(channel_detail_argots(sheet.posts[0])) if sheet.detail else (),
            page_index=index,
            page_count=page_count,
        )
        for index, sheet in enumerate(sheets, 1)
    ]


def channel_push_batches(target: Target, pages: Sequence[ChannelPushPage]) -> Iterator[Sequence[ChannelPushPage]]:
    limit = FORWARD_IMAGE_LIMIT if target.scope == "QQClient" else 1
    for start in range(0, len(pages), limit):
        yield pages[start : start + limit]


async def send_channel_push(target: Target, pages: Sequence[ChannelPushPage]) -> None:
    # Target.select() can silently fall back to another Bot when this one is offline.
    if not target.self_id:
        raise ValueError("动态频道推送缺少 Bot ID")
    bot = get_bot(target.self_id)
    if bot.adapter.get_name() != target.adapter:
        raise ValueError("动态频道推送适配器不匹配")

    first = pages[0]
    if target.scope == "QQClient" and first.page_count > 1:
        message = image_forward(
            (page.image for page in pages),
            bot_id=bot.self_id,
            title="罗德岛动态频道",
            start=first.page_index - 1,
            count=first.page_count,
        )
    else:
        message = UniMessage.image(raw=first.image)
    receipt = await message.send(target=target, bot=bot, fallback=False)
    if not first.argots:
        return

    # Delivery is complete. Never retry the image because the local reply binding failed.
    try:
        reply = receipt.get_reply(0)
        if not reply or not reply.id:
            logger.warning("动态频道推送回执无可引用的消息 ID，无法登记暗语")
            return
        await add_argot_from_hook(reply.id, [argot.dump() for argot in first.argots])
    except (OSError, ValueError, LookupError, TypeError, RuntimeError) as error:
        logger.warning("动态频道推送已送达，暗语登记失败：{}", type(error).__name__)
