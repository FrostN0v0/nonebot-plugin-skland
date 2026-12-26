"""动态频道全局只读授权、群订阅和按群确认送达。"""

import json
import asyncio
from time import time
from typing import cast
from collections import defaultdict
from dataclasses import field, dataclass
from contextlib import asynccontextmanager
from collections.abc import Sequence, AsyncIterator

from sqlalchemy import select
from nonebot import logger, get_bots
from sqlalchemy.exc import IntegrityError
from nonebot_plugin_orm import get_session
from nonebot.exception import AdapterException
from sqlalchemy.ext.asyncio import AsyncSession
from playwright.async_api import Error as PlaywrightError
from nonebot_plugin_alconna.uniseg import Target, SerializeFailed

from . import channel_push
from ..api.channel import ChannelFeedClient
from ..schemas.arknights.channel import ArkChannelPage
from ..exception import LoginException, RequestException
from ..db_handler import get_default_character, get_character_by_index
from ..model import SkUser, Character, ChannelSubscription, ChannelAuthorization

_state_lock = asyncio.Lock()
_poll_lock = asyncio.Lock()
_feed = ChannelFeedClient()


@dataclass(frozen=True, slots=True)
class ChannelStatus:
    authorized: bool
    subscribed: bool
    last_checked_at: int | None


@dataclass(frozen=True, slots=True)
class ChannelCandidate:
    owner_id: int
    role_index: int | None
    account_id: int
    character_id: int
    uid: str
    access_token: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class _Source:
    generation: int
    owner_id: int
    uid: str
    access_token: str = field(repr=False)


@asynccontextmanager
async def _transaction() -> AsyncIterator[AsyncSession]:
    # Only serialize short local state changes, never a confirmation, request, render or send.
    async with _state_lock, get_session() as session, session.begin():
        yield session


def _destination(target: Target) -> str:
    if target.private or not target.self_id or not target.adapter:
        raise ValueError("订阅需要可主动发送的群聊或频道")
    data = target.dump()
    data.pop("extra", None)
    if data.get("platforms"):
        data["platforms"].sort()
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


async def _source(session: AsyncSession) -> _Source | None:
    row = (
        await session.execute(
            select(ChannelAuthorization.generation, SkUser.owner_id, Character.uid, SkUser.access_token)
            .join_from(ChannelAuthorization, Character, ChannelAuthorization.character_id == Character.id)
            .join(Character.account)
            .where(Character.app_code == "arknights")
        )
    ).one_or_none()
    if row is None or not row.access_token:
        return None
    return _Source(*row)


async def channel_status(target: Target | None) -> ChannelStatus:
    async with _transaction() as session:
        authorized = await _source(session) is not None
        subscribed = target is not None and await session.get(ChannelSubscription, _destination(target)) is not None
        checked = await session.scalar(select(ChannelAuthorization.last_checked_at))
        return ChannelStatus(authorized, subscribed, checked)


async def _candidate(session: AsyncSession, owner_id: int, role_index: int | None) -> ChannelCandidate:
    if role_index is None:
        role = await get_default_character(owner_id, "arknights", session)
        if role is None:
            raise ValueError("请先扫码绑定方舟角色，并设置默认角色或用 -r 指定角色序号")
    else:
        role = await get_character_by_index(owner_id, "arknights", role_index, session)
        if role is None:
            raise ValueError("方舟角色序号无效，请通过「森空岛角色」查看当前序号")
    if not role.account.access_token:
        raise ValueError("该角色所属账号未保存 token，请扫码绑定或在私聊中更新账号")
    return ChannelCandidate(owner_id, role_index, role.account_id, role.id, role.uid, role.account.access_token)


async def prepare_channel_authorization(owner_id: int, *, role_index: int | None) -> ChannelCandidate:
    async with _transaction() as session:
        return await _candidate(session, owner_id, role_index)


def _baseline(state: ChannelAuthorization, page: ArkChannelPage) -> None:
    seen = set(state.seen_ids)
    seen.update(cast(str, post.id) for post in page.posts)
    state.seen_ids = sorted(seen)
    state.last_checked_at = int(time())


async def authorize_channel(candidate: ChannelCandidate, *, target: Target | None) -> bool:
    """Verify the confirmed role, then publish the grant and optional subscription atomically."""
    global _feed
    async with _transaction() as session:
        if await _source(session) is not None:
            return False
        if await _candidate(session, candidate.owner_id, candidate.role_index) != candidate:
            raise ValueError("授权角色或绑定已变化，请重新确认")
    feed = ChannelFeedClient()
    page, _ = await feed.fetch(uid=candidate.uid, access_token=candidate.access_token, known_ids=None)
    try:
        async with _transaction() as session:
            state = await session.get(ChannelAuthorization, 1, with_for_update=True)
            if state is not None and await _source(session) is not None:
                return False
            if await _candidate(session, candidate.owner_id, candidate.role_index) != candidate:
                raise ValueError("授权角色或绑定已变化，请重新确认")
            if state is None:
                state = ChannelAuthorization(id=1, generation=0, seen_ids=[])
                session.add(state)
            state.generation += 1
            state.character_id = candidate.character_id
            _baseline(state, page)
            if target is not None:
                await _subscribe(session, _destination(target))
    except IntegrityError:
        # Another process can win the first insertion of the singleton row.
        if (await channel_status(None)).authorized:
            return False
        raise
    _feed = feed
    return True


async def revoke_channel(owner_id: int, *, is_superuser: bool) -> bool | None:
    global _feed
    async with _transaction() as session:
        state = await session.get(ChannelAuthorization, 1, with_for_update=True)
        if state is None or state.character_id is None:
            return False
        owner = await session.scalar(
            select(SkUser.owner_id).join(SkUser.characters).where(Character.id == state.character_id)
        )
        if not is_superuser and owner_id != owner:
            return None
        state.character_id = None
        _feed = ChannelFeedClient()
        return True


async def _subscribe(session: AsyncSession, destination: str) -> bool:
    if await session.get(ChannelSubscription, destination) is not None:
        return False
    session.add(ChannelSubscription(target=destination, pending_ids=[]))
    return True


async def subscribe_channel(target: Target) -> bool | None:
    """None requests consent. Existing groups can also restart a paused feed this way."""
    destination = _destination(target)
    async with _transaction() as session:
        source = await _source(session)
        if source is None:
            return None
        if await session.scalar(select(ChannelSubscription.target).limit(1)) is not None:
            return await _subscribe(session, destination)

    # No polls run while the subscriber list is empty. Do not replay that interval.
    try:
        page, _ = await _feed.fetch(uid=source.uid, access_token=source.access_token, known_ids=None)
    except LoginException:
        await _expire(source, [destination])
        return None
    async with _transaction() as session:
        if await _source(session) != source:
            raise RequestException("频道授权已变化，请重新订阅")
        if await session.scalar(select(ChannelSubscription.target).limit(1)) is None:
            state = await session.get_one(ChannelAuthorization, 1)
            _baseline(state, page)
        return await _subscribe(session, destination)


async def unsubscribe_channel(target: Target) -> bool:
    async with _transaction() as session:
        row = await session.get(ChannelSubscription, _destination(target))
        if row is None:
            return False
        await session.delete(row)
        return True


async def _expire(source: _Source, destinations: Sequence[str]) -> None:
    global _feed
    async with _transaction() as session:
        # A failed read using an old token must not invalidate a new binding or grant.
        if await _source(session) != source:
            return
        state = await session.get_one(ChannelAuthorization, 1)
        state.character_id = None
        _feed = ChannelFeedClient()
    logger.warning("动态频道授权已失效，保留群订阅并暂停推送")
    bots = get_bots()
    notified: set[tuple[str, str]] = set()
    for destination in destinations:
        data = json.loads(destination)
        bot = bots.get(data["self_id"])
        if bot is None or bot.adapter.get_name() != data["adapter"]:
            continue
        adapter = bot.adapter.get_name().split(maxsplit=1)[0].lower()
        for name in bot.config.superusers:
            prefix, _, user_id = name.rpartition(":")
            if (prefix and prefix != adapter) or (adapter, user_id) in notified:
                continue
            notified.add((adapter, user_id))
            try:
                await Target.user(user_id).send(
                    "动态频道授权已失效，推送已暂停。请更新绑定后重新「授权动态频道」。", bot=bot
                )
            except (AdapterException, SerializeFailed, OSError, ValueError, NotImplementedError) as error:
                logger.warning("动态频道授权失效通知发送失败：{}", type(error).__name__)


async def _enqueue(source: _Source, page: ArkChannelPage) -> dict[tuple[str, ...], list[str]]:
    """Commit discovery and all pending deliveries together, before rendering."""
    groups: dict[tuple[str, ...], list[str]] = defaultdict(list)
    async with _transaction() as session:
        if await _source(session) != source:
            return groups
        state = await session.get_one(ChannelAuthorization, 1)
        known = set(state.seen_ids)
        ids = [cast(str, post.id) for post in page.posts]
        new = [key for key in ids if key not in known]
        if new:
            state.seen_ids = state.seen_ids + new
        state.last_checked_at = int(time())
        for sub in await session.scalars(select(ChannelSubscription)):
            if new:
                sub.pending_ids = sub.pending_ids + new
            if sub.pending_ids:
                pending = set(sub.pending_ids)
                # Retry only posts still visible to the authorized role, in official feed order.
                if selected := tuple(key for key in ids if key in pending):
                    groups[selected].append(sub.target)
    return groups


async def _deliver(destination: str, generation: int, pages: list[channel_push.ChannelPushPage]) -> None:
    target = Target.load(json.loads(destination))
    for batch in channel_push.channel_push_batches(target, pages):
        ids = {key for sheet in batch for key in sheet.post_ids}
        async with _transaction() as session:
            # Rendering and earlier deliveries may have taken long enough for revocation or unsubscription.
            current = await session.scalar(
                select(ChannelAuthorization.generation).where(ChannelAuthorization.character_id.is_not(None))
            )
            sub = await session.get(ChannelSubscription, destination)
            if current != generation or sub is None or not ids.issubset(sub.pending_ids):
                return
        try:
            await channel_push.send_channel_push(target, batch)
        except (AdapterException, SerializeFailed, OSError, LookupError, RuntimeError, ValueError) as error:
            # Adapters have different failure types. A failed batch must not block other subscribers.
            logger.warning("动态频道推送未送达，将在下次检查时重试：{}", type(error).__name__)
            return
        async with _transaction() as session:
            sub = await session.get(ChannelSubscription, destination)
            if sub is not None:
                sub.pending_ids = [key for key in sub.pending_ids if key not in ids]


async def poll_channel() -> None:
    if _poll_lock.locked():
        return
    async with _poll_lock:
        async with _transaction() as session:
            source = await _source(session)
            if source is None:
                return
            subscriptions = (
                await session.execute(select(ChannelSubscription.target, ChannelSubscription.pending_ids))
            ).all()
            if not subscriptions:
                return
            state = await session.get_one(ChannelAuthorization, 1)
            known = set(state.seen_ids)
            destinations = [sub.target for sub in subscriptions]
            for sub in subscriptions:
                known.difference_update(sub.pending_ids)
        try:
            page, emojis = await _feed.fetch(uid=source.uid, access_token=source.access_token, known_ids=known)
        except LoginException:
            await _expire(source, destinations)
            return
        except RequestException:
            logger.warning("动态频道检查失败，下次检查时重试")
            return

        groups = await _enqueue(source, page)
        if not groups:
            return
        posts = {post.id: post for post in page.posts}
        for ids, recipients in groups.items():
            selected = ArkChannelPage(posts=[posts[key] for key in ids], hasMore=False)
            try:
                pages = await channel_push.render_channel_push(selected, emojis)
            except (asyncio.TimeoutError, PlaywrightError) as error:
                logger.warning("动态频道推送图渲染失败，下次检查时重试：{}", type(error).__name__)
                continue
            for destination in recipients:
                await _deliver(destination, source.generation, pages)
