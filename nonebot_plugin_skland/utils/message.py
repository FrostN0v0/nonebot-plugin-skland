"""Small interaction helpers shared by commands."""

import contextlib
from pathlib import Path
from typing import Literal
from collections.abc import Sequence

from nonebot import get_driver
from nonebot_plugin_user import UserSession
from nonebot_plugin_alconna import Text, Image, Segment, CustomNode, UniMessage, message_reaction

from ..exception import SklandException
from .background import BackgroundImage

_FORWARD_IMAGE_LIMIT = 16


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


async def send_paged_images(
    images: Sequence[bytes], *, platform: str, bot_id: str, title: str, attachment: Segment | None = None
) -> None:
    """Send ordered images, batching QQ forwards and quoting only the first message."""
    if (count := len(images)) > 1 and platform == "QQClient":
        for start in range(0, count, _FORWARD_IMAGE_LIMIT):
            nodes = [
                CustomNode(bot_id, f"{title} {index + 1}/{count}", UniMessage.image(raw=images[index]))
                for index in range(start, min(start + _FORWARD_IMAGE_LIMIT, count))
            ]
            message = UniMessage.reference(*nodes)
            if attachment is not None:
                message.append(attachment)
            await message.send(reply_to=start == 0)
        return
    for index, image in enumerate(images):
        message = UniMessage.image(raw=image)
        if attachment is not None:
            message.append(attachment)
        await message.send(reply_to=index == 0)
