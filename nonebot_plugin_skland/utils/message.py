"""Small interaction helpers shared by commands."""

import contextlib
from pathlib import Path
from typing import Literal
from itertools import islice
from collections.abc import Iterable, Sequence

from nonebot import get_driver
from nonebot_plugin_user import UserSession
from nonebot_plugin_alconna import Text, Image, Segment, CustomNode, UniMessage, message_reaction

from ..config import config
from ..exception import SklandException
from .background import BackgroundImage


def build_background_argot_segment(background: BackgroundImage) -> Image | list[Segment]:
    if isinstance(background, Path):
        return Image(path=background)
    url = str(background)
    return [Text(url), Image(url=url)]


def send_reaction(
    user_session: UserSession, emoji: Literal["fail", "done", "processing", "received", "unmatch"]
) -> None:
    emoji_map = {
        "fail": ["10060", "❌"],
        "done": ["144", "🎉"],
        "processing": ["66", "❤"],
        "received": ["124", "👌"],
        "unmatch": ["326", "🤖"],
    }

    async def send() -> None:
        with contextlib.suppress(Exception):
            await message_reaction(emoji_map[emoji][0] if user_session.platform == "QQClient" else emoji_map[emoji][1])

    get_driver().task_group.start_soon(send)


async def send_request_error(error: SklandException) -> None:
    """Present API failures only at the interactive command boundary."""
    await UniMessage(f"接口请求失败,{error.args[0]}").send(at_sender=True)


def image_forward(pages: Iterable[tuple[str, bytes]], *, bot_id: str) -> UniMessage:
    return UniMessage.reference(*(CustomNode(bot_id, title, UniMessage.image(raw=image)) for title, image in pages))


async def send_image_forwards(pages: Iterable[tuple[str, bytes]], *, bot_id: str, reply_first: bool = False) -> None:
    """按原顺序发送已命名的图片，保留跨消息的页码或范围。"""
    remaining = iter(pages)
    limit = config.forward_image_limit
    while batch := tuple(islice(remaining, limit)):
        await image_forward(batch, bot_id=bot_id).send(reply_to=reply_first)
        reply_first = False


async def send_paged_images(
    images: Sequence[bytes], *, platform: str, bot_id: str, title: str, forward_single: bool = False
) -> None:
    """Send ordered images, batching QQ forwards and quoting only the first message."""
    count = len(images)
    if platform == "QQClient" and (count > 1 or forward_single):
        pages = ((f"{title} {index}/{count}", image) for index, image in enumerate(images, 1))
        await send_image_forwards(pages, bot_id=bot_id, reply_first=True)
        return
    for index, image in enumerate(images):
        await UniMessage.image(raw=image).send(reply_to=index == 0)
