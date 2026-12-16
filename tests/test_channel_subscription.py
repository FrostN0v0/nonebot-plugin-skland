import asyncio
from types import SimpleNamespace

import pytest
from sqlalchemy import select, update


def _feed(*ids):
    from nonebot.compat import type_validate_python

    from nonebot_plugin_skland.schemas.arknights.channel import ArkChannelPage, ArkChannelEmojis

    posts = [{"id": key, "title": key, "isNew": False} for key in ids]
    return type_validate_python(ArkChannelPage, {"posts": posts, "hasMore": False}), ArkChannelEmojis()


def _group(group="101", *, bot="42", scope="QQClient", adapter="OneBot V11"):
    from nonebot_plugin_alconna.uniseg import Target

    return Target(group, self_id=bot, scope=scope, adapter=adapter)


@pytest.fixture
async def channel(app, mocker):
    from nonebot_plugin_orm import get_session

    from nonebot_plugin_skland.services import channel_push
    from nonebot_plugin_skland.model import SkUser, Character
    from nonebot_plugin_skland.db_handler import set_default_character
    from nonebot_plugin_skland.services import channel_subscription as subscriptions

    async with get_session() as session, session.begin():
        for key, owner in enumerate((10, 10, 20), 1):
            user = SkUser(
                owner_id=owner, access_token=f"test-{key}", skland_user_id=f"remote-{key}", cred="x", cred_token="y"
            )
            session.add(user)
            await session.flush()
            role = Character(
                account_id=user.id,
                app_code="arknights",
                uid=f"uid-{key}",
                role_id=f"uid-{key}",
                channel_master_id="1",
                server_name="官服",
                nickname=f"博士{key}",
                is_skland_default=False,
            )
            session.add(role)
            await session.flush()
            if key != 2:
                await set_default_character(owner, "arknights", role.id, session)
    mocker.patch.object(subscriptions, "_feed", subscriptions.ChannelFeedClient())
    fetch = mocker.patch.object(subscriptions.ChannelFeedClient, "fetch", return_value=_feed("p1", "p2"))
    render = mocker.patch.object(channel_push, "render_ark_channel", return_value=b"channel-jpeg")
    send = mocker.patch.object(channel_push, "send_channel_push")
    return SimpleNamespace(service=subscriptions, group=_group(), fetch=fetch, render=render, send=send)


async def test_onebot_group_confirmation_activates_selected_role_and_subscribes(channel, app, mocker, monkeypatch):
    from nonebot import get_adapter
    from nonebot_plugin_user import params
    from nonebot.message import handle_event
    from nonebot_plugin_user.models import User
    from nonebot.adapters.onebot.v11 import Bot, Adapter, Message, GroupMessageEvent

    from nonebot_plugin_skland.config import config
    from nonebot_plugin_skland.matcher import skland
    from nonebot_plugin_skland.commands import channel_subscription as command

    def event(message_id, text):
        return GroupMessageEvent(
            time=0,
            self_id=42,
            post_type="message",
            sub_type="normal",
            message_type="group",
            group_id=101,
            user_id=810,
            message_id=message_id,
            message=Message(text),
            original_message=Message(text),
            raw_message=text,
            font=0,
            sender={"role": "admin", "user_id": 810},
        )

    messages = []
    original_prompt = command.prompt

    async def bounded_prompt(message, *, timeout, rule):
        return await original_prompt(message, timeout=2, rule=rule)

    async def send(bot, event, message, **kwargs):
        messages.append(str(message))
        if len(messages) == 1:
            channel.fetch.assert_not_awaited()
            await handle_event(bot, confirmation)
        return {"message_id": 21100 + len(messages)}

    monkeypatch.setattr(config, "channel_check_interval", 15)
    mocker.patch.object(params, "get_user", return_value=User(id=10, name="channel-owner"))
    mocker.patch.object(command, "prompt", new=bounded_prompt)
    confirmation = event(21102, "确认")
    adapter = get_adapter(Adapter)
    bot = Bot(adapter, "42")
    mocker.patch.object(adapter, "_call_api", return_value={})
    monkeypatch.setattr(Bot, "send", send)
    # NoneBug only instruments matchers known at setup, not the waiter's dynamically registered matcher.
    with app.provider.context({skland.priority: [skland]}):
        await handle_event(bot, event(21101, "/skland channel sub -r 2"))

    assert "15 分钟" in messages[0]
    assert "订阅本群" in messages[-1]
    assert (await channel.service.channel_status(channel.group)).subscribed
    channel.fetch.assert_awaited_once_with(uid="uid-2", access_token="test-2", known_ids=None)


async def _authorize(channel, *, owner=10, index=None, subscribe=True):
    service = channel.service
    candidate = await service.prepare_channel_authorization(owner, role_index=index)
    assert await service.authorize_channel(candidate, target=channel.group if subscribe else None)
    return candidate


async def test_global_authorization_pins_selected_role_but_reads_the_current_token(channel):
    from nonebot_plugin_orm import get_session

    from nonebot_plugin_skland.model import SkUser
    from nonebot_plugin_skland.db_handler import get_default_character

    service = channel.service
    assert await service.subscribe_channel(channel.group) is None
    assert not (await service.channel_status(channel.group)).subscribed
    channel.fetch.assert_not_awaited()
    selected = await _authorize(channel, index=2)
    channel.fetch.assert_awaited_once_with(uid="uid-2", access_token="test-2", known_ids=None)
    assert await service.subscribe_channel(channel.group) is False
    assert await service.subscribe_channel(_group(bot="43")) is True
    assert await service.subscribe_channel(_group("102")) is True
    assert not (await service.channel_status(_group("103"))).subscribed
    assert await service.revoke_channel(20, is_superuser=False) is None
    assert (await service.channel_status(channel.group)).authorized
    async with get_session() as session, session.begin():
        default = await get_default_character(10, "arknights", session)
        assert default.uid == "uid-1"
        await session.execute(update(SkUser).where(SkUser.id == selected.account_id).values(access_token="rotated"))

    channel.fetch.return_value = _feed("p2", "p1")
    await service.poll_channel()
    channel.fetch.assert_awaited_with(uid="uid-2", access_token="rotated", known_ids={"p1", "p2"})
    channel.render.assert_not_awaited()
    channel.send.assert_not_awaited()
    assert await service.unsubscribe_channel(channel.group)
    status = await service.channel_status(channel.group)
    assert status.authorized
    assert not status.subscribed
    channel.fetch.return_value = _feed("news", "p2", "p1")
    await service.poll_channel()
    assert channel.fetch.await_count == 3
    assert channel.render.await_count == 1
    assert {(call.args[0].self_id, call.args[0].id) for call in channel.send.await_args_list} == {
        ("43", "101"),
        ("42", "102"),
    }
    for call in channel.send.await_args_list:
        assert [sheet.post_ids for sheet in call.args[1]] == [("news",)]
        assert call.args[1][0].argots


async def test_no_history_after_proactive_grant_or_idle_period(channel):
    service = channel.service
    await _authorize(channel, subscribe=False)
    assert not (await service.channel_status(channel.group)).subscribed
    for post_id in ("idle-1", "idle-2"):
        channel.fetch.reset_mock()
        channel.fetch.return_value = _feed(post_id, "p1")
        await service.poll_channel()
        channel.fetch.assert_not_awaited()
        assert await service.subscribe_channel(channel.group)
        await service.poll_channel()
        channel.send.assert_not_awaited()
        assert await service.unsubscribe_channel(channel.group)


async def test_authorization_requires_own_role_and_valid_token(channel):
    from nonebot_plugin_orm import get_session

    from nonebot_plugin_skland.model import SkUser
    from nonebot_plugin_skland.exception import LoginException

    service = channel.service
    with pytest.raises(ValueError, match="绑定"):
        await service.prepare_channel_authorization(30, role_index=None)
    with pytest.raises(ValueError, match="序号"):
        await service.prepare_channel_authorization(10, role_index=3)
    async with get_session() as session, session.begin():
        await session.execute(update(SkUser).where(SkUser.owner_id == 20).values(access_token=None))
    with pytest.raises(ValueError, match="扫码"):
        await service.prepare_channel_authorization(20, role_index=None)
    channel.fetch.assert_not_awaited()
    channel.fetch.side_effect = LoginException("rejected")
    with pytest.raises(LoginException):
        await _authorize(channel)
    status = await service.channel_status(channel.group)
    assert not status.authorized
    assert not status.subscribed


@pytest.mark.parametrize("when", ["prompt", "validation"])
async def test_changed_binding_cannot_be_authorized_from_an_old_confirmation(channel, when):
    from nonebot_plugin_orm import get_session

    from nonebot_plugin_skland.model import SkUser

    service = channel.service
    candidate = await service.prepare_channel_authorization(10, role_index=None)

    async def replace_token(**kwargs):
        async with get_session() as session, session.begin():
            await session.execute(update(SkUser).where(SkUser.id == candidate.account_id).values(access_token="new"))
        return _feed("new")

    if when == "prompt":
        await replace_token()
    else:
        channel.fetch.side_effect = replace_token
    with pytest.raises(ValueError, match="重新确认"):
        await service.authorize_channel(candidate, target=channel.group)
    assert channel.fetch.await_count == int(when == "validation")
    status = await service.channel_status(channel.group)
    assert not status.authorized
    assert not status.subscribed


async def test_first_verified_grant_wins_and_late_confirmation_does_not_subscribe(channel):
    service = channel.service
    first = await service.prepare_channel_authorization(10, role_index=None)
    second = await service.prepare_channel_authorization(20, role_index=None)
    started, release = asyncio.Event(), asyncio.Event()

    async def validate(*, uid, **kwargs):
        if uid == "uid-1":
            started.set()
            await release.wait()
        return _feed(uid)

    channel.fetch.side_effect = validate
    late = asyncio.create_task(service.authorize_channel(first, target=channel.group))
    try:
        await asyncio.wait_for(started.wait(), 2)
        assert await service.authorize_channel(second, target=_group("202"))
    finally:
        release.set()
    assert not await late
    assert not (await service.channel_status(channel.group)).subscribed
    assert (await service.channel_status(_group("202"))).subscribed
    assert await service.revoke_channel(10, is_superuser=False) is None
    assert await service.revoke_channel(20, is_superuser=False)
    assert (await service.channel_status(_group("202"))).subscribed


async def test_failed_groups_only_retry_unsent_posts_and_keep_independent_progress(channel):
    from nonebot_plugin_skland import tasks

    service = channel.service
    await _authorize(channel)
    other = _group("202", scope="Telegram", adapter="Telegram")
    assert await service.subscribe_channel(other)
    news = [str(i) for i in range(9)]
    channel.fetch.return_value = _feed(*news, "p1")
    delivered = []

    async def send(target, pages):
        if target.id == "202" and pages[0].post_ids == ("8",):
            raise RuntimeError("offline")
        delivered.append((target.id, [key for page in pages for key in page.post_ids]))

    channel.send.side_effect = send
    await tasks.run_channel_updates()
    assert sorted(delivered) == [("101", news), ("202", news[:8])]
    assert channel.render.await_count == 2
    channel.send.reset_mock()
    channel.send.side_effect = None
    service._feed = service.ChannelFeedClient()
    await tasks.run_channel_updates()
    await tasks.run_channel_updates()
    assert channel.send.await_count == 1
    target, batch = channel.send.await_args.args
    assert target.id == "202"
    assert [page.post_ids for page in batch] == [("8",)]
    assert channel.render.await_count == 3


@pytest.mark.parametrize("operation", ["revoke", "unsub"])
async def test_cancel_during_render_prevents_delivery(channel, operation):
    service = channel.service
    await _authorize(channel)
    channel.fetch.return_value = _feed("latest")

    async def cancel(_):
        if operation == "unsub":
            assert await service.unsubscribe_channel(channel.group)
        else:
            assert await service.revoke_channel(99, is_superuser=True)
        return b"picture"

    channel.render.side_effect = cancel
    await service.poll_channel()
    channel.send.assert_not_awaited()
    status = await service.channel_status(channel.group)
    assert status.subscribed is (operation == "revoke")
    assert status.authorized is (operation == "unsub")


async def test_login_failure_pauses_once_notifies_only_superusers_and_reauthorization_resumes(channel, mocker):
    from nonebot_plugin_alconna.uniseg import Target

    from nonebot_plugin_skland.exception import LoginException, RequestException

    service = channel.service
    await _authorize(channel)
    await service.subscribe_channel(_group("202"))
    bot = mocker.Mock()
    bot.adapter.get_name.return_value = "OneBot V11"
    bot.config.superusers = {"onebot:444", "telegram:555"}
    mocker.patch.object(service, "get_bots", return_value={"42": bot})
    notice = mocker.patch.object(Target, "send", autospec=True)
    channel.fetch.side_effect = RequestException("transport error")
    await service.poll_channel()
    assert (await service.channel_status(channel.group)).authorized
    notice.assert_not_awaited()
    channel.fetch.side_effect = LoginException("private remote message")
    await service.poll_channel()
    status = await service.channel_status(channel.group)
    assert status.subscribed
    assert not status.authorized
    assert await service.subscribe_channel(channel.group) is None
    await service.poll_channel()
    assert channel.fetch.await_count == 3
    assert notice.await_count == 1
    recipient, text = notice.await_args.args
    assert recipient.private
    assert recipient.id == "444"
    assert "private" not in text
    channel.fetch.side_effect = None
    channel.fetch.return_value = _feed("during-pause")
    await _authorize(channel, owner=20, subscribe=False)
    channel.fetch.return_value = _feed("after", "p1", "during-pause")
    await service.poll_channel()
    assert {call.args[0].id for call in channel.send.await_args_list} == {"101", "202"}
    for call in channel.send.await_args_list:
        assert call.args[1][0].post_ids == ("after",)


@pytest.mark.parametrize("reason", ["unbind", "sync"])
async def test_removing_the_authorized_role_pauses_but_preserves_groups(channel, reason):
    from nonebot_plugin_orm import get_session

    from nonebot_plugin_skland.model import SkUser
    from nonebot_plugin_skland.services import binding
    from nonebot_plugin_skland.schemas import BindingAccountSnapshot
    from nonebot_plugin_skland.account import reconcile_account_characters

    service = channel.service
    selected = await _authorize(channel)
    async with get_session() as session:
        if reason == "unbind":
            plan = await binding.prepare_account_unbind(10, [selected.account_id], session)
            await binding.commit_account_unbind(plan, session)
        else:
            account = await session.scalar(select(SkUser).where(SkUser.id == selected.account_id))
            snapshot = BindingAccountSnapshot(skland_user_id=account.skland_user_id, roles=[])
            await reconcile_account_characters(account, snapshot, session)
            await session.commit()
    channel.fetch.reset_mock()
    await service.poll_channel()
    channel.fetch.assert_not_awaited()
    status = await service.channel_status(channel.group)
    assert not status.authorized
    assert status.subscribed


async def test_overlapping_polls_and_stale_failure_cannot_erase_new_grant(channel):
    from nonebot_plugin_skland.exception import LoginException

    service = channel.service
    await _authorize(channel)
    started, release = asyncio.Event(), asyncio.Event()

    async def fetch(*, uid, **kwargs):
        if uid == "uid-1":
            started.set()
            await release.wait()
            raise LoginException("old")
        return _feed("p3")

    channel.fetch.side_effect = fetch
    polling = asyncio.create_task(service.poll_channel())
    try:
        await asyncio.wait_for(started.wait(), 2)
        await asyncio.wait_for(service.poll_channel(), 2)
        assert await service.revoke_channel(10, is_superuser=False)
        await _authorize(channel, owner=20, subscribe=False)
    finally:
        release.set()
    await polling
    assert channel.fetch.await_count == 3
    assert (await service.channel_status(channel.group)).authorized
    assert await service.revoke_channel(20, is_superuser=False)
