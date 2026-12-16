from types import SimpleNamespace

import pytest


async def test_channel_management_shortcuts(app, mocker, monkeypatch, tmp_path):
    from nonebot_plugin_alconna import command_manager

    from nonebot_plugin_skland import hook
    from nonebot_plugin_skland.matcher import skland_command

    original = tmp_path / "original.db"
    command_manager.dump_cache(original, command=skland_command)
    monkeypatch.setattr(hook, "shortcut_cache", tmp_path / "shortcuts.db")
    monkeypatch.setattr(hook.config, "check_res_update", False)
    mocker.patch.object(hook, "update_data_resources")
    try:
        await hook.startup()
        for shortcut, action in (
            ("订阅动态频道", "sub"),
            ("取消订阅动态频道", "unsub"),
            ("动态频道订阅状态", "status"),
            ("授权动态频道", "auth"),
            ("取消动态频道授权", "revoke"),
        ):
            for text in (f"/skland channel {action}", f"/{shortcut}", shortcut):
                result = skland_command.parse(text)
                assert result.matched, result.error_info
                assert result.find(f"channel.{action}")
                if action in {"sub", "auth"}:
                    selected = skland_command.parse(f"{text}   -r 2")
                    assert selected.matched, selected.error_info
                    assert selected.query(f"channel.{action}.role.role_index") == 2
                    assert not skland_command.parse(f"{text}-r 2").matched
        manual = skland_command.parse("/动态频道 -r 2 -i 5 -f")
        assert manual.matched
        assert manual.find("channel.favored")
        assert manual.query("channel.role.role_index") == 2
        assert manual.query("channel.index.post_index") == 5
    finally:
        command_manager.delete_shortcut(skland_command)
        command_manager.load_cache(original, command=skland_command)
        command_manager.records.clear()


@pytest.mark.parametrize(
    "command",
    [
        "channel sub auth",
        "channel sub unsub",
        "channel status -r 1",
        "channel revoke -r 2",
        "channel -r 2 sub",
        "channel sub -a",
        "channel -f auth",
        "channel status -i 2",
        "channel unsub -p 2",
        "channel sub unbind",
        "12345 channel auth",
        "channel sub 12345",
    ],
)
def test_management_rejects_multiple_operations_and_query_options(app, command):
    from nonebot_plugin_skland.matcher import skland_command

    assert not skland_command.parse(f"/skland {command}").matched


@pytest.fixture
async def manage_channel(app, make_user_session, mocker):
    from nonebot_plugin_orm import get_session
    from nonebot_plugin_uninfo import Role, Member
    from nonebot_plugin_alconna.uniseg import Target, UniMessage

    from nonebot_plugin_skland.commands import channel_subscription as command

    bot = mocker.Mock(self_id="bot")
    bot.adapter.get_name.return_value = "OneBot V11"
    prompt = mocker.patch.object(command, "prompt")
    services = mocker.patch.object(command, "subscriptions", autospec=True)
    services.channel_status.return_value = SimpleNamespace(authorized=False, subscribed=True, last_checked_at=None)
    services.subscribe_channel.return_value = None
    services.authorize_channel.return_value = True
    messages = []

    async def send(message, **kwargs):
        messages.append(message.extract_plain_text())

    mocker.patch.object(UniMessage, "send", new=send)

    async with get_session() as session:

        async def run(action, *, role="ADMINISTRATOR", private=False, superuser=False, index=None):
            user = await make_user_session(session, 942, private=private)
            user.session.member = Member(user=user.platform_user, role=Role(role)) if not private else None
            target = Target(user.session.scene.id, private=private, source="event-id", extra={"trigger": "secret"})
            await command.channel_subscription_handler(
                user, session, bot, target, action, is_superuser=superuser, role_index=index
            )
            return messages[-1]

        yield SimpleNamespace(run=run, services=services, prompt=prompt, session=session, bot=bot)


@pytest.mark.parametrize("action", ["sub", "unsub", "auth"])
async def test_member_cannot_change_subscription_or_authorize(manage_channel, action):
    assert "管理员" in await manage_channel.run(action, role="MEMBER")
    assert not manage_channel.services.mock_calls
    manage_channel.prompt.assert_not_awaited()


async def test_member_can_see_paused_group_subscription(manage_channel):
    text = await manage_channel.run("status", role="MEMBER")
    assert "已订阅" in text
    assert "未授权" in text
    assert manage_channel.services.channel_status.await_args.args[0].id == "group"


async def test_owner_can_unsubscribe_without_revoking_authorization(manage_channel):
    manage_channel.services.unsubscribe_channel.return_value = True
    assert "已取消" in await manage_channel.run("unsub", role="OWNER")
    manage_channel.services.revoke_channel.assert_not_awaited()


@pytest.mark.parametrize("action", ["sub", "unsub", "status"])
async def test_even_superuser_needs_group_for_subscription(manage_channel, action):
    assert "群聊" in await manage_channel.run(action, private=True, superuser=True)
    assert not manage_channel.services.mock_calls


@pytest.mark.parametrize(
    ("superuser", "revoked", "expected"), [(False, None, "仅授权者"), (False, True, "保留"), (True, True, "保留")]
)
async def test_private_revocation_uses_callers_identity(manage_channel, superuser, revoked, expected):
    manage_channel.services.revoke_channel.return_value = revoked
    assert expected in await manage_channel.run("revoke", private=True, superuser=superuser)
    manage_channel.services.revoke_channel.assert_awaited_once_with(942, is_superuser=superuser)


@pytest.mark.parametrize(("reply", "expected"), [("取消", "已取消"), (None, "超时")])
async def test_first_subscription_requires_confirmation(manage_channel, reply, expected):
    from nonebot_plugin_alconna import UniMessage

    manage_channel.prompt.return_value = UniMessage(reply) if reply else None
    assert expected in await manage_channel.run("sub")
    manage_channel.services.authorize_channel.assert_not_awaited()


async def test_first_subscription_scopes_consent_and_releases_session(manage_channel, mocker):
    from nonebot_plugin_alconna.uniseg import Target, UniMessage

    from nonebot_plugin_skland.commands import channel_subscription as command

    services = manage_channel.services
    destination = mocker.patch.object(command, "get_target", return_value=Target("other-group"))

    async def consent(message, *, timeout, rule):
        assert not manage_channel.session.in_transaction()
        assert timeout == 60
        assert "全部动态" in message.extract_plain_text()
        assert "所有订阅群" in message.extract_plain_text()
        event = mocker.Mock()
        event.get_user_id.return_value = "942"
        event.get_plaintext.return_value = "确认"
        assert not await rule(manage_channel.bot, event)
        destination.return_value = Target("group")
        assert not await rule(mocker.Mock(), event)
        event.get_user_id.return_value = "another-user"
        assert not await rule(manage_channel.bot, event)
        event.get_user_id.return_value = "942"
        assert await rule(manage_channel.bot, event)
        return UniMessage("确认")

    manage_channel.prompt.side_effect = consent
    assert "订阅本群" in await manage_channel.run("sub", index=2)
    services.prepare_channel_authorization.assert_awaited_once_with(942, role_index=2)
    target = services.subscribe_channel.await_args.args[0]
    assert (target.id, target.self_id, target.adapter, target.scope) == ("group", "bot", "OneBot V11", "QQClient")
    assert not target.source
    assert "trigger" not in target.extra
    services.authorize_channel.assert_awaited_once_with(
        services.prepare_channel_authorization.return_value, target=target
    )


async def test_private_superuser_can_authorize_without_subscribing(manage_channel):
    from nonebot_plugin_alconna import UniMessage

    manage_channel.prompt.return_value = UniMessage("确认")
    assert "已授权" in await manage_channel.run("auth", private=True, superuser=True)
    services = manage_channel.services
    services.authorize_channel.assert_awaited_once_with(
        services.prepare_channel_authorization.return_value, target=None
    )
    services.subscribe_channel.assert_not_awaited()


@pytest.mark.parametrize("action", ["sub", "auth"])
async def test_existing_authorization_never_reads_or_replaces_callers_binding(manage_channel, action):
    services = manage_channel.services
    services.channel_status.return_value.authorized = True
    services.subscribe_channel.return_value = True
    text = await manage_channel.run(action, index=2)
    assert ("已订阅" if action == "sub" else "不能覆盖") in text
    services.prepare_channel_authorization.assert_not_awaited()
    services.authorize_channel.assert_not_awaited()
    manage_channel.prompt.assert_not_awaited()


async def test_no_confirmation_without_a_usable_role(manage_channel):
    manage_channel.services.prepare_channel_authorization.side_effect = ValueError("请先绑定方舟角色")
    assert "请先绑定" in await manage_channel.run("sub")
    manage_channel.prompt.assert_not_awaited()


async def test_failed_confirmation_does_not_disclose_remote_error(manage_channel):
    from nonebot_plugin_alconna import UniMessage

    from nonebot_plugin_skland.exception import SklandException

    manage_channel.prompt.return_value = UniMessage("确认")
    manage_channel.services.authorize_channel.side_effect = SklandException("secret")
    text = await manage_channel.run("sub")
    assert "失败" in text
    assert "secret" not in text
    manage_channel.services.subscribe_channel.assert_awaited_once()
