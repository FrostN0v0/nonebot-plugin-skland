"""Small interaction helpers shared by commands."""

import contextlib
from pathlib import Path
from typing import Literal
from collections.abc import Iterable, Sequence

from nonebot import get_driver
from nonebot_plugin_user import UserSession
from nonebot_plugin_alconna import Text, Image, Segment, CustomNode, UniMessage, message_reaction

from ..exception import SklandException
from .background import BackgroundImage

FORWARD_IMAGE_LIMIT = 16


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


def image_forward(images: Iterable[bytes], *, bot_id: str, title: str, start: int, count: int) -> UniMessage:
    return UniMessage.reference(
        *(
            CustomNode(bot_id, f"{title} {index}/{count}", UniMessage.image(raw=image))
            for index, image in enumerate(images, start + 1)
        )
    )


async def send_paged_images(
    images: Sequence[bytes], *, platform: str, bot_id: str, title: str, forward_single: bool = False
) -> None:
    """Send ordered images, batching QQ forwards and quoting only the first message."""
    count = len(images)
    if platform == "QQClient" and (count > 1 or forward_single):
        for start in range(0, count, FORWARD_IMAGE_LIMIT):
            batch = images[start : start + FORWARD_IMAGE_LIMIT]
            message = image_forward(batch, bot_id=bot_id, title=title, start=start, count=count)
            await message.send(reply_to=start == 0)
        return
    for index, image in enumerate(images):
        await UniMessage.image(raw=image).send(reply_to=index == 0)
