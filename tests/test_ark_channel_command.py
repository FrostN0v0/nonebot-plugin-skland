import pytest


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("options", "source_page", "item_index", "offset", "page_sizes", "platform"),
    [
        ({}, 1, None, 0, (8,), "QQClient"),
        ({"page_index": 2}, 2, None, 8, (1,), "QQClient"),
        ({"show_all": True}, None, None, 0, (0,), "QQClient"),
        ({"show_all": True}, None, None, 0, (8,), "QQClient"),
        ({"show_all": True}, None, None, 0, (8, 1), "QQClient"),
        ({"show_all": True}, None, None, 0, (8, 8, 1), "QQClient"),
        ({"show_all": True}, None, None, 0, (8, 8, 1), "Discord"),
        ({"post_index": 3}, None, 3, 2, (1,), "QQClient"),
    ],
)
async def test_channel_uses_selected_accounts_token_after_releasing_session(
    app, make_user_session, mocker, options, source_page, item_index, offset, page_sizes, platform
):
    from nonebot_plugin_orm import get_session
    from nonebot.compat import type_validate_python
    from nonebot_plugin_alconna import Image, Reference, UniMessage

    from nonebot_plugin_skland.config import config
    from nonebot_plugin_skland.commands import channel
    from nonebot_plugin_skland.model import SkUser, Character
    from nonebot_plugin_skland.db_handler import get_default_character, set_default_character
    from nonebot_plugin_skland.schemas.arknights.channel import ArkChannelPage, ArkChannelEmojis

    mocker.patch.object(config, "forward_image_limit", 2)
    async with get_session() as session:
        owner_id = 901
        ids = []
        for index in (1, 2):
            account = SkUser(owner_id=owner_id, access_token=f"test-token-{index}", cred="cred", cred_token="token")
            session.add(account)
            await session.flush()
            character = Character(
                account_id=account.id,
                app_code="arknights",
                uid=f"uid-{index}",
                role_id=f"role-{index}",
                channel_master_id="1",
                server_name="官服",
                nickname=f"博士{index}",
                is_skland_default=False,
            )
            session.add(character)
            await session.flush()
            ids.append(character.id)
        await set_default_character(owner_id, "arknights", ids[0], session)
        user_session = await make_user_session(session, owner_id)
        mocker.patch.object(type(user_session), "platform", new_callable=mocker.PropertyMock, return_value=platform)
        views = []
        messages = []
        reactions = mocker.patch.object(channel, "send_reaction")
        count = sum(page_sizes)

        async def load(*, uid, access_token, page_index, favored, post_index):
            assert not session.in_transaction()
            assert (uid, access_token, page_index, favored, post_index) == (
                "uid-2",
                "test-token-2",
                source_page,
                True,
                item_index,
            )
            posts = [{"id": str(index), "type": "text", "content": "动态"} for index in range(count)]
            page = type_validate_python(ArkChannelPage, {"posts": posts, "hasMore": source_page == 1})
            return page, ArkChannelEmojis(emojis={}), offset

        async def render(view):
            assert not session.in_transaction()
            assert view.favored
            assert view.detail is (item_index is not None)
            views.append(view)
            return f"channel-page-{len(views)}".encode()

        async def send(message, *, reply_to):
            assert not session.in_transaction()
            assert [call.args[1] for call in reactions.call_args_list] == ["processing"]
            messages.append((message, reply_to))

        mocker.patch.object(channel, "get_ark_channel", new=load)
        mocker.patch.object(channel, "render_ark_channel", new=render)
        mocker.patch.object(UniMessage, "send", new=send)
        await channel.channel_handler(user_session, session, role_index=2, favored=True, **options)

        assert tuple(len(view.posts) for view in views) == page_sizes
        assert [post.index for view in views for post in view.posts] == list(range(offset + 1, offset + count + 1))
        show_all = options.get("show_all", False)
        if show_all:
            assert [view.page_index for view in views] == list(range(1, len(page_sizes) + 1))
            assert [view.has_more for view in views] == [True] * (len(page_sizes) - 1) + [False]
        else:
            assert [view.page_index for view in views] == [source_page]
            assert [view.has_more for view in views] == [source_page == 1]
        assert [reply_to for _, reply_to in messages] == [index == 0 for index in range(len(messages))]
        expected_images = [f"channel-page-{index}".encode() for index in range(1, len(page_sizes) + 1)]
        if show_all and platform == "QQClient":
            batches = [message[Reference][0].children for message, _ in messages]
            assert [len(batch) for batch in batches] == ([2, 1] if len(page_sizes) == 3 else [len(page_sizes)])
            assert [node.content[Image][0].raw for batch in batches for node in batch] == expected_images
        else:
            assert all(not message.has(Reference) for message, _ in messages)
            assert [message[Image][0].raw for message, _ in messages] == expected_images
        assert [call.args[1] for call in reactions.call_args_list] == ["processing", "done"]
        default = await get_default_character(owner_id, "arknights", session)
        assert default is not None
        assert default.id == ids[0]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("options", "access_token", "expected_text", "requests"),
    [
        ({"page_index": 0}, "test-token", "页码必须从 1 开始", 0),
        ({}, None, "未保存 token", 0),
        ({"page_index": 2}, "test-token", "没有第 2 页", 1),
        ({"post_index": 27}, "test-token", "没有编号 #27", 1),
    ],
)
async def test_channel_rejects_unavailable_pages_without_sending_an_image(
    app, make_user_session, mocker, options, access_token, expected_text, requests
):
    from nonebot_plugin_orm import get_session
    from nonebot_plugin_alconna import UniMessage

    from nonebot_plugin_skland.commands import channel
    from nonebot_plugin_skland.model import SkUser, Character
    from nonebot_plugin_skland.db_handler import set_default_character

    async with get_session() as session:
        account = SkUser(owner_id=901, access_token=access_token, cred="cred", cred_token="token")
        session.add(account)
        await session.flush()
        role = Character(
            account_id=account.id,
            app_code="arknights",
            uid="test-uid",
            role_id="test-role",
            channel_master_id="1",
            server_name="官服",
            nickname="博士",
            is_skland_default=False,
        )
        session.add(role)
        await session.flush()
        await set_default_character(901, "arknights", role.id, session)
        user_session = await make_user_session(session, 901)
        messages = []

        async def send(message, **kwargs):
            assert not session.in_transaction()
            messages.append(message.extract_plain_text())

        load = mocker.patch.object(channel, "get_ark_channel", return_value=None)
        render = mocker.patch.object(channel, "render_ark_channel")
        reactions = mocker.patch.object(channel, "send_reaction")
        mocker.patch.object(UniMessage, "send", new=send)
        if options.get("page_index") == 0:
            await session.rollback()
        await channel.channel_handler(user_session, session, **options)

        assert len(messages) == 1
        assert expected_text in messages[0]
        assert load.await_count == requests
        render.assert_not_awaited()
        assert all(call.args[1] != "done" for call in reactions.call_args_list)


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({"show_all": True, "page_index": 1}, "只能选一个"),
        ({"show_all": True, "post_index": 1}, "只能选一个"),
        ({"page_index": 1, "post_index": 1}, "只能选一个"),
        ({"post_index": 0}, "编号必须从 1 开始"),
    ],
)
async def test_channel_rejects_invalid_options_before_auth(app, mocker, options, expected):
    from nonebot_plugin_alconna import UniMessage

    from nonebot_plugin_skland.commands import channel

    messages = []

    async def send(message, **kwargs):
        messages.append(message.extract_plain_text())

    mocker.patch.object(UniMessage, "send", new=send)
    select_role = mocker.patch.object(channel, "check_user_character")
    await channel.channel_handler(mocker.sentinel.user, mocker.sentinel.session, **options)

    assert len(messages) == 1
    assert expected in messages[0]
    select_role.assert_not_awaited()


@pytest.mark.parametrize(
    ("case", "base_id"),
    [
        pytest.param(case, 20_000 + 10 * index, id=case)
        for index, case in enumerate(("images", "empty", "unavailable", "other-reply", "audio", "audio-unavailable"))
    ],
)
async def test_channel_detail_replies_with_the_quoted_posts_media(app, mocker, monkeypatch, tmp_path, case, base_id):
    from nonebot import get_adapter
    from nonebot_plugin_user import params
    from nonebot_plugin_user.models import User
    from nonebot.compat import type_validate_python
    from nonebot_plugin_argot.matcher import argot_cmd
    from nonebot_plugin_argot import extension, data_source
    from nonebot.adapters.onebot.v11.event import Reply, Sender
    from nonebot.adapters.onebot.v11 import Bot, Adapter, Message, MessageSegment, PrivateMessageEvent

    from nonebot_plugin_skland.matcher import skland
    from nonebot_plugin_skland.commands import channel
    from nonebot_plugin_skland.schemas.arknights.channel import ArkChannelPage, ArkChannelEmojis

    base = "https://web.hycdn.cn/arknights/communication_channel/post-image/v1/"
    first, second = f"{base}a.png", f"{base}b.png"
    hd = f"{base}b-h1440.png"
    is_audio = case.startswith("audio")
    sources = [] if case == "empty" or is_audio else [first, second]
    art = [{"type": "image", "url": url} for url in sources]
    audio_url = "https://web.hycdn.cn/arknights/communication_channel/audio/track.mp3"
    audio_bytes = b"ID3\x04\x00\x00\x00\x00\x00\x00"
    media = {"type": "music", "url": audio_url} if is_audio else {"type": "audio", "coverUrl": f"{base}audio.png"}
    page = type_validate_python(
        ArkChannelPage,
        {
            "hasMore": False,
            "posts": [
                {
                    "type": "music" if is_audio else "pic",
                    "coverUrl": f"{base}cover.png",
                    "assets": [*art, media],
                }
            ],
        },
    )
    mocker.patch.object(
        channel, "check_user_character", return_value=(mocker.Mock(access_token="token"), mocker.Mock(uid="owned-uid"))
    )
    load = mocker.patch.object(channel, "get_ark_channel", return_value=(page, ArkChannelEmojis(emojis={}), 2))
    resolved = [None, None] if case == "unavailable" else [first, hd]
    resolve = mocker.patch.object(channel, "resolve_ark_channel_illustrations", return_value=resolved)
    detail = b"detail"
    mocker.patch.object(channel, "render_ark_channel", return_value=detail)
    download = mocker.patch.object(
        channel, "download_ark_channel_audio", return_value=None if case == "audio-unavailable" else audio_bytes
    )
    mocker.patch.object(channel, "send_reaction")
    mocker.patch.object(params, "get_user", return_value=User(id=901, name="channel-test"))
    mocker.patch.object(extension, "argot_data", [])
    cache = tmp_path / "argot.json"
    cache.write_text("[]", encoding="utf-8")
    mocker.patch.object(data_source, "JSON_FILE", cache)

    def private_message(message_id: int, text: str, reply: Reply | None = None) -> PrivateMessageEvent:
        return PrivateMessageEvent(
            time=0,
            self_id=12345,
            post_type="message",
            message_type="private",
            sub_type="friend",
            message_id=message_id,
            user_id=901,
            message=Message(text),
            original_message=Message(text),
            raw_message=text,
            font=0,
            sender=Sender(user_id=901),
            reply=reply,
        )

    # Alconna caches incoming message contents by ID across test cases.
    command = private_message(base_id, "/skland channel -i 3")
    detail_id = base_id + 1
    message_id = base_id + 2 if case == "other-reply" else detail_id
    reply = Reply(
        time=0,
        message_id=message_id,
        real_id=message_id,
        message_type="private",
        sender=Sender(user_id=12345),
        message=Message(MessageSegment.image("detail.png")),
    )
    event = private_message(base_id + 3, "/audio" if is_audio else "/img", reply)
    feedback = {
        "empty": "这条动态没有插图",
        "unavailable": "有 2 张插图暂时无法发送",
        "audio-unavailable": "这条动态的音频暂时无法获取",
        "other-reply": "该暗语不存在或已过期",
    }
    recipient = {"message_type": "private", "user_id": 901}
    detail_message = MessageSegment.reply(command.message_id) + MessageSegment.image(detail)
    try:
        async with app.test_matcher([skland, argot_cmd]) as ctx:
            bot = ctx.create_bot(base=Bot, adapter=get_adapter(Adapter), self_id="12345")
            # Run the real adapter send path so Argot is persisted by the outgoing API hook.
            monkeypatch.setattr(type(bot), "send", Bot.send)
            api_calls = mocker.spy(ctx, "got_call_api")
            ctx.receive_event(bot, command)
            ctx.should_call_api("send_msg", {**recipient, "message": detail_message}, result={"message_id": detail_id})

            ctx.receive_event(bot, event)
            if case == "images":
                replies = [Message(MessageSegment.image(url)) for url in (first, hd)]
            elif case == "audio":
                replies = [Message(MessageSegment.record(audio_bytes))]
            elif case == "other-reply":
                replies = [MessageSegment.reply(message_id) + MessageSegment.text(feedback[case])]
            else:
                replies = [Message(feedback[case])]
            for index, message in enumerate(replies, base_id + 5):
                ctx.should_call_api("send_msg", {**recipient, "message": message}, result={"message_id": index})
            if case == "images":
                ctx.receive_event(bot, private_message(base_id + 4, "原图", reply))
                ctx.should_not_pass_rule(argot_cmd)
    finally:
        argot_cmd.command().shortcut("img", delete=True)
        if is_audio:
            argot_cmd.command().shortcut("audio", delete=True)

    # Argot dispatch catches subscriber exceptions, including failed adapter assertions.
    assert [call.kwargs["message"] for call in api_calls.call_args_list] == [detail_message, *replies]
    load.assert_awaited_once()
    if is_audio:
        download.assert_awaited_once_with(audio_url)
    else:
        download.assert_not_awaited()
    if case in ("empty", "other-reply") or is_audio:
        resolve.assert_not_awaited()
    else:
        resolve.assert_awaited_once_with(sources)


@pytest.mark.parametrize(
    ("all_option", "index_option", "removed_option"),
    [
        ("-a", "-i", "-o"),
        ("--all", "--index", "--original"),
    ],
)
def test_channel_public_options_parse(app, all_option, index_option, removed_option):
    from nonebot_plugin_skland.matcher import skland_command

    all_posts = skland_command.parse(f"/skland channel -f {all_option}")
    assert all_posts.matched
    assert all_posts.find("channel.all")
    assert all_posts.find("channel.favored")
    detail_command = f"/skland channel {index_option} 5"
    detail = skland_command.parse(detail_command)
    assert detail.matched
    assert detail.query("channel.index.post_index") == 5
    assert not skland_command.parse(f"{detail_command} {removed_option}").matched
