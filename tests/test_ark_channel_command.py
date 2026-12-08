import pytest


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("options", "source_page", "item_index", "offset"),
    [({"page_index": 2}, 2, None, 8), ({"show_all": True}, None, None, 0), ({"post_index": 3}, None, 3, 2)],
)
async def test_channel_uses_selected_accounts_token_after_releasing_session(
    app, make_user_session, mocker, options, source_page, item_index, offset
):
    from nonebot_plugin_orm import get_session
    from nonebot.compat import type_validate_python
    from nonebot_plugin_alconna import Image, Reference, UniMessage

    from nonebot_plugin_skland.commands import channel
    from nonebot_plugin_skland.model import SkUser, Character
    from nonebot_plugin_skland.db_handler import get_default_character, set_default_character
    from nonebot_plugin_skland.schemas.arknights.channel import ArkChannelPage, ArkChannelEmojis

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
        messages = []
        reactions = mocker.patch.object(channel, "send_reaction")

        async def load(*, uid, access_token, page_index, favored, post_index, include_emojis):
            assert not session.in_transaction()
            assert (uid, access_token, page_index, favored, post_index, include_emojis) == (
                "uid-2",
                "test-token-2",
                source_page,
                True,
                item_index,
                True,
            )
            page = type_validate_python(
                ArkChannelPage, {"posts": [{"id": "1", "type": "text", "content": "动态"}], "hasMore": False}
            )
            return page, ArkChannelEmojis(emojis={}), offset

        async def render(view):
            assert not session.in_transaction()
            assert (view.page_index, view.favored, view.detail) == (source_page, True, item_index is not None)
            assert [post.index for post in view.posts] == [offset + 1]
            return [b"channel-image", b"next-image"] if options.get("show_all") else [b"channel-image"]

        async def send(message, **kwargs):
            assert not session.in_transaction()
            assert [call.args[1] for call in reactions.call_args_list] == ["processing"]
            messages.append(message)

        mocker.patch.object(channel, "get_ark_channel", new=load)
        mocker.patch.object(channel, "render_ark_channel", new=render)
        mocker.patch.object(UniMessage, "send", new=send)
        await channel.channel_handler(
            user_session, session, mocker.Mock(self_id="bot"), role_index=2, favored=True, **options
        )

        assert len(messages) == 1
        if options.get("show_all"):
            nodes = messages[0][Reference][0].children
            assert [node.content[Image][0].raw for node in nodes] == [b"channel-image", b"next-image"]
            assert [node.name for node in nodes] == ["我的赞 1/2", "我的赞 2/2"]
        else:
            assert messages[0][Image][0].raw == b"channel-image"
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
        await channel.channel_handler(user_session, session, mocker.Mock(self_id="bot"), **options)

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
        ({"original": True}, "请同时用 -i"),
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
    await channel.channel_handler(mocker.sentinel.user, mocker.sentinel.session, mocker.sentinel.bot, **options)

    assert len(messages) == 1
    assert expected in messages[0]
    select_role.assert_not_awaited()


@pytest.mark.parametrize("with_illustrations", [True, False])
async def test_channel_originals_send_only_illustration_links(app, mocker, with_illustrations):
    from nonebot.compat import type_validate_python
    from nonebot_plugin_alconna import Image, UniMessage

    from nonebot_plugin_skland.commands import channel
    from nonebot_plugin_skland.schemas.arknights.channel import ArkChannelPage, ArkChannelEmojis

    base = "https://web.hycdn.cn/arknights/communication-channel/post-image/v1/"
    assets = [{"type": "image", "url": f"{base}{name}.png"} for name in ("a", "b")] if with_illustrations else []
    page = type_validate_python(
        ArkChannelPage,
        {"posts": [{"id": "3", "type": "pic", "coverUrl": f"{base}cover.png", "assets": assets}], "hasMore": False},
    )
    mocker.patch.object(
        channel, "check_user_character", return_value=(mocker.Mock(access_token="token"), mocker.Mock(uid="owned-uid"))
    )
    load = mocker.patch.object(channel, "get_ark_channel", return_value=(page, ArkChannelEmojis(emojis={}), 2))
    download = mocker.patch.object(
        channel,
        "get_ark_channel_image_links",
        return_value=(
            mocker.Mock(url=f"{base}a.png", original=True),
            mocker.Mock(url=f"{base}b-h1440.png", original=False),
        ),
    )
    render = mocker.patch.object(channel, "render_ark_channel")
    mocker.patch.object(channel, "send_reaction")
    messages = []

    async def send(message, **kwargs):
        messages.append(message)

    mocker.patch.object(UniMessage, "send", new=send)
    await channel.channel_handler(
        mocker.Mock(user_id=901),
        mocker.Mock(rollback=mocker.AsyncMock()),
        mocker.Mock(self_id="bot"),
        post_index=3,
        original=True,
    )

    assert not load.await_args.kwargs["include_emojis"]
    assert len(messages) == 1
    assert not messages[0][Image]
    text = messages[0].extract_plain_text()
    if with_illustrations:
        assert f"1. 原图\n{base}a.png" in text
        assert f"2. 官方高清图（原图不可用）\n{base}b-h1440.png" in text
        assert "cover.png" not in text
        assert len(download.await_args.args[0]) == 2
    else:
        assert "没有可获取的插图" in text
        download.assert_not_awaited()
    render.assert_not_awaited()


@pytest.mark.parametrize(
    ("all_option", "index_option", "original_option"), [("-a", "-i", "-o"), ("--all", "--index", "--original")]
)
def test_channel_public_options_parse(app, all_option, index_option, original_option):
    from nonebot_plugin_skland.matcher import skland_command

    all_posts = skland_command.parse(f"/skland channel -f {all_option}")
    assert all_posts.matched
    assert all_posts.find("channel.all")
    assert all_posts.find("channel.favored")
    detail = skland_command.parse(f"/skland channel {index_option} 5 {original_option}")
    assert detail.matched
    assert detail.query("channel.index.post_index") == 5
    assert detail.find("channel.original")
