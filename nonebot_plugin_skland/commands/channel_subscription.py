"""罗德岛动态频道订阅与全局只读授权。"""

from datetime import datetime

from nonebot.adapters import Bot, Event
from nonebot_plugin_user import UserSession
from nonebot_plugin_alconna import UniMessage
from nonebot_plugin_waiter.unimsg import prompt
from nonebot_plugin_orm import async_scoped_session
from nonebot_plugin_alconna.uniseg import Target, get_target

from ..config import config
from ..account import exclusive_account_operation
from ..services import channel_subscription as subscriptions
from ..exception import LoginException, SklandException, AccountOperationInProgress


async def _authorize(
    owner_id: int,
    role_index: int | None,
    origin_bot: Bot,
    origin: Target,
    sender_id: str,
    subscribe: bool,
) -> str:
    async def confirmation(bot: Bot, event: Event) -> bool:
        # 部分适配器的 session_id 只有用户 ID，另行限定 Bot 和会话目标。
        if bot is not origin_bot or event.get_user_id() != sender_id:
            return False
        if event.get_plaintext().strip() not in {"确认", "取消"}:
            return False
        reply = get_target(event, bot)
        return reply == origin and reply.parent_id == origin.parent_id

    async with exclusive_account_operation(owner_id):
        try:
            candidate = await subscriptions.prepare_channel_authorization(owner_id, role_index=role_index)
        except ValueError as error:
            return str(error)

        role = "默认方舟角色" if role_index is None else f"第 {role_index} 个方舟角色"
        message = UniMessage()
        if not origin.private:
            message.at(sender_id).text("\n")
        message.text(
            f"是否授权 Bot 使用你的{role}，每 {config.channel_check_interval} 分钟读取一次全部动态，"
            "向所有订阅群推送新动态？不会点赞或修改已读状态，可随时撤销授权。\n"
        )
        if subscribe:
            message.text("授权成功后将同时订阅本群。\n")
        message.text("请在 60 秒内回复「确认」或「取消」。")
        response = await prompt(message, timeout=60, rule=confirmation)
        if response is None:
            return "确认超时，未授权动态频道"
        if response.extract_plain_text().strip() != "确认":
            return "已取消动态频道授权操作"

        try:
            activated = await subscriptions.authorize_channel(candidate, target=origin if subscribe else None)
        except ValueError as error:
            return str(error)
        if not activated:
            return "已有其他人完成授权，请重新订阅本群" if subscribe else "已有全局授权，未更换授权"
        return "已授权动态频道并订阅本群" if subscribe else "已授权动态频道"


async def _manage(
    user_session: UserSession,
    owner_id: int,
    bot: Bot,
    msg_target: Target,
    action: str,
    is_superuser: bool,
    role_index: int | None,
) -> str:
    if action == "revoke":
        revoked = await subscriptions.revoke_channel(owner_id, is_superuser=is_superuser)
        if revoked is None:
            return "仅授权者本人或 Bot 超管可撤销动态频道授权"
        return "已撤销动态频道授权，保留各群订阅" if revoked else "动态频道尚无全局授权"

    private = msg_target.private or user_session.session.scene.is_private
    if private and action != "auth":
        return "请在群聊或频道中管理本群订阅"
    member = user_session.session.member
    if action != "status" and not is_superuser:
        if (
            private
            or not member
            or not member.role
            or member.role.id
            not in {
                "OWNER",
                "ADMINISTRATOR",
                "CHANNEL_ADMINISTRATOR",
            }
        ):
            return "仅群主、管理员或 Bot 超管可管理动态频道订阅和授权"

    target = Target(
        msg_target.id,
        parent_id=msg_target.parent_id,
        channel=msg_target.channel,
        private=private,
        self_id=bot.self_id,
        adapter=bot.adapter.get_name(),
        scope=msg_target.scope or user_session.scope,
        platform=user_session.session.platform,
    )
    if action == "status":
        status = await subscriptions.channel_status(target)
        checked = (
            datetime.fromtimestamp(status.last_checked_at).strftime("%Y-%m-%d %H:%M:%S")
            if status.last_checked_at is not None
            else "尚未检查"
        )
        return (
            f"本群动态频道：{'已订阅' if status.subscribed else '未订阅'}\n"
            f"全局授权：{'已授权' if status.authorized else '未授权'}\n最近检查：{checked}"
        )
    if action == "unsub":
        removed = await subscriptions.unsubscribe_channel(target)
        return "已取消本群动态频道订阅" if removed else "本群未订阅动态频道"
    if action == "sub":
        subscribed = await subscriptions.subscribe_channel(target)
        if subscribed is not None:
            return "已订阅本群动态频道" if subscribed else "本群已订阅动态频道"
    elif (await subscriptions.channel_status(None)).authorized:
        return "动态频道已有全局授权，不能覆盖"

    return await _authorize(owner_id, role_index, bot, target, user_session.platform_user.id, action == "sub")


async def channel_subscription_handler(
    user_session: UserSession,
    session: async_scoped_session,
    bot: Bot,
    msg_target: Target,
    action: str,
    *,
    is_superuser: bool,
    role_index: int | None = None,
) -> None:
    owner_id = user_session.user_id
    await session.rollback()
    try:
        text = await _manage(user_session, owner_id, bot, msg_target, action, is_superuser, role_index)
    except AccountOperationInProgress:
        text = "你已有账号操作正在进行，请完成后再试"
    except LoginException:
        text = "动态频道授权失败，请扫码绑定或在私聊中更新账号后重试"
    except SklandException:
        text = "动态频道访问失败，请稍后重试"
    await UniMessage(text).send(at_sender=not msg_target.private)
