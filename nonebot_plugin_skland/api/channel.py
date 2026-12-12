"""Authenticated reads for the in-game Rhodes Island channel."""

import re
import asyncio
from io import BytesIO
from typing import Any
from collections.abc import Sequence

import httpx
from pydantic import ValidationError
from nonebot.compat import type_validate_python

from .login import SklandLoginAPI
from ..exception import LoginException, RequestException
from ..schemas.arknights.channel import (
    ARK_CHANNEL_PAGE_SIZE,
    ArkChannelPage,
    ArkChannelEmojis,
    channel_audio_url,
    channel_illustration_candidates,
)

_CHANNEL_URL = "https://ak-webview.hypergryph.com/sub-server/communication-channel/api/"
_IMAGE_PROBE_CONCURRENCY = 4
# Bot adapters may fetch a remote image in full; bound it before handing off the URL.
_IMAGE_SEND_MAX_BYTES = 5_000_000
_IMAGE_MIME = re.compile(r"image/[a-z0-9][a-z0-9!#$&^_.+-]*")
_AUDIO_SEND_MAX_BYTES = 10_000_000


def _channel_data(response: httpx.Response, scope: str) -> dict[str, Any]:
    status = response.status_code
    if status in (401, 403):
        raise LoginException("动态频道授权失败，请使用 token 或扫码更新所属账号")
    if not response.is_success:
        raise RequestException(f"{scope}请求失败（HTTP {status}）")
    try:
        payload = response.json()
    except ValueError:
        raise RequestException(f"{scope}返回无效 JSON") from None
    if not isinstance(payload, dict) or type(code := payload.get("code")) is not int:
        raise RequestException(f"{scope}响应格式错误")
    if code == 1001:
        raise LoginException("动态频道授权失败，请使用 token 或扫码更新所属账号")
    if code != 0:
        raise RequestException(f"{scope}请求失败（业务码 {code}）")
    if not isinstance(data := payload.get("data"), dict):
        raise RequestException(f"{scope}响应格式错误")
    return data


async def _role_token(uid: str, access_token: str) -> str:
    try:
        grant = await SklandLoginAPI.get_grant_code(access_token, 1)
        if isinstance(grant, str) and grant:
            token = await SklandLoginAPI.get_role_token_by_uid(uid, grant)
            if isinstance(token, str) and token:
                return token
    except RequestException:
        raise LoginException("无法取得方舟角色授权，请使用 token 或扫码更新所属账号") from None
    except (AttributeError, KeyError, TypeError, ValueError):
        raise RequestException("方舟角色授权响应格式错误") from None
    raise RequestException("方舟角色授权响应格式错误")


async def _get_posts(client: httpx.AsyncClient, params: dict[str, str | int]) -> ArkChannelPage:
    response = await client.get("posts", params=params)
    return type_validate_python(ArkChannelPage, _channel_data(response, "频道动态"))


async def _select_posts(
    client: httpx.AsyncClient, *, page_index: int | None, favored: bool, post_index: int | None
) -> tuple[ArkChannelPage, int] | None:
    params: dict[str, str | int] = {"category": "favorites" if favored else "all", "limit": ARK_CHANNEL_PAGE_SIZE}
    seen: set[str] = set()
    aggregate: ArkChannelPage | None = None
    offset = 0
    current_page = 1
    while True:
        page = await _get_posts(client, params)
        cursor = page.nextCursor if page.hasMore else None
        if page.hasMore and (not cursor or cursor in seen):
            raise RequestException("频道动态分页游标未推进")

        if post_index is not None:
            index = post_index - offset - 1
            if index < len(page.posts):
                return ArkChannelPage(posts=[page.posts[index]], hasMore=False), post_index - 1
        elif page_index is None:
            if aggregate is None:
                aggregate = page
            else:
                aggregate.posts.extend(page.posts)
            if cursor is None:
                aggregate.hasMore = False
                aggregate.nextCursor = None
                return aggregate, 0
        elif current_page == page_index:
            return page, offset

        if cursor is None:
            return None
        seen.add(cursor)
        params["cursor"] = cursor
        if post_index is not None or page_index is not None:
            offset += len(page.posts)
            current_page += 1


async def get_ark_channel(
    *,
    uid: str,
    access_token: str,
    page_index: int | None = 1,
    favored: bool = False,
    post_index: int | None = None,
) -> tuple[ArkChannelPage, ArkChannelEmojis, int] | None:
    """Read a page, the complete list, or one 1-based post; return its zero-based offset."""
    if page_index is not None and page_index < 1:
        raise ValueError("page_index must be positive")
    if post_index is not None and post_index < 1:
        raise ValueError("post_index must be positive")
    try:
        role_token = await _role_token(uid, access_token)
        async with httpx.AsyncClient(base_url=_CHANNEL_URL, follow_redirects=False, timeout=10) as client:
            auth = await client.post("auth/token", json={"token": role_token})
            bearer = _channel_data(auth, "频道授权").get("accessToken")
            if not isinstance(bearer, str) or not bearer or not bearer.isascii() or not bearer.isprintable():
                raise RequestException("频道授权响应缺少访问令牌")
            client.headers["Authorization"] = f"Bearer {bearer}"
            result = await _select_posts(client, page_index=page_index, favored=favored, post_index=post_index)
            if result is None:
                return None
            page, offset = result
            if not page.posts:
                return page, ArkChannelEmojis(), offset
            response = await client.get("emojis")
            emojis = type_validate_python(ArkChannelEmojis, _channel_data(response, "频道表情"))
            return page, emojis, offset
    except httpx.RequestError:
        raise RequestException("无法连接频道服务，请稍后重试") from None
    except ValidationError:
        raise RequestException("频道数据格式错误") from None


async def _can_send_image(client: httpx.AsyncClient, url: str) -> bool:
    # A bare request never merges the client's cookie jar, even if the CDN sets cookies.
    request = httpx.Request("GET", url, headers={"Range": "bytes=0-0"})
    try:
        response = await client.send(request, stream=True)
        try:
            content_type = response.headers.get("content-type", "").partition(";")[0].strip().lower()
            if response.status_code not in (200, 206) or not _IMAGE_MIME.fullmatch(content_type):
                return False
            length = (
                response.headers.get("content-range", "").partition("/")[2]
                if response.status_code == 206
                else response.headers.get("content-length", "")
            )
            return (
                length.isascii()
                and length.isdecimal()
                and len(length) < 10
                and 0 < int(length) <= _IMAGE_SEND_MAX_BYTES
            )
        finally:
            await response.aclose()
    except httpx.RequestError:
        return False


async def resolve_ark_channel_illustrations(sources: Sequence[str]) -> list[str | None]:
    """Resolve a sendable original or official HD rendition for each cached source, in order."""
    limit = asyncio.Semaphore(_IMAGE_PROBE_CONCURRENCY)
    async with httpx.AsyncClient(follow_redirects=False, trust_env=False, timeout=10) as client:

        async def resolve(source: str) -> str | None:
            async with limit:
                for url in channel_illustration_candidates(source):
                    if await _can_send_image(client, url):
                        return url
            return None

        return await asyncio.gather(*(resolve(source) for source in sources))


async def download_ark_channel_audio(source: str) -> bytes | None:
    if not (url := channel_audio_url(source)):
        return None
    try:
        async with (
            httpx.AsyncClient(follow_redirects=False, trust_env=False, timeout=10) as client,
            client.stream("GET", url, headers={"Accept-Encoding": "identity"}) as response,
        ):
            content_type = response.headers.get("content-type", "").partition(";")[0].strip().lower()
            if response.status_code != 200 or content_type != "audio/mpeg":
                return None
            length = response.headers.get("content-length", "")
            if length and (
                not length.isascii() or not length.isdecimal() or len(length) > 8 or int(length) > _AUDIO_SEND_MAX_BYTES
            ):
                return None
            audio = BytesIO()
            async for chunk in response.aiter_bytes():
                if audio.tell() + len(chunk) > _AUDIO_SEND_MAX_BYTES:
                    return None
                audio.write(chunk)
            return audio.getvalue() or None
    except httpx.RequestError:
        return None
