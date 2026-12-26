from datetime import datetime, timedelta

import pytest


def feed(posts):
    from nonebot.compat import type_validate_python

    from nonebot_plugin_skland.schemas.arknights.channel import ArkChannelPage, ArkChannelEmojis

    return type_validate_python(ArkChannelPage, {"posts": posts, "hasMore": False}), ArkChannelEmojis()


@pytest.fixture
def onebot(app, mocker):
    from nonebot import get_adapter
    from nonebot_plugin_argot import extension
    from nonebot_plugin_alconna.uniseg import Target
    from nonebot.adapters.onebot.v11 import Bot, Adapter

    adapter = get_adapter(Adapter)
    bot = Bot(adapter, "12345")
    mocker.patch("nonebot.get_bots", return_value={"54321": Bot(adapter, "54321"), bot.self_id: bot})
    mocker.patch.object(extension, "argot_data", [])
    api = mocker.patch.object(adapter, "_call_api", return_value={"message_id": 23456})
    target = Target("7788", self_id=bot.self_id, adapter=adapter.get_name(), scope="QQClient")
    return bot, target, api


@pytest.mark.parametrize(("count", "sizes"), [(2, [2]), (8, [8]), (9, [8, 1]), (17, [8, 8, 1])])
async def test_public_list_keeps_only_selected_posts_in_source_order(app, mocker, count, sizes):
    from nonebot_plugin_skland.services import channel_push

    posts = [
        {
            "id": str(i * 3),
            "title": f"新闻 {i}",
            "isFavorited": True,
            "isNew": True,
            "likedBy": [{"name": "私人点赞名单"}],
        }
        for i in range(count, 0, -1)
    ]
    render = mocker.patch.object(channel_push, "render_ark_channel", return_value=b"list")
    pages = await channel_push.render_channel_push(*feed(posts))
    assert [len(page.post_ids) for page in pages] == sizes
    assert [post_id for page in pages for post_id in page.post_ids] == [post["id"] for post in posts]
    assert all(not page.argots for page in pages)
    for call, page in zip(render.await_args_list, pages, strict=True):
        view = call.args[0]
        assert view.push
        assert not view.detail
        assert [post.title for post in view.posts] == [f"新闻 {int(key) // 3}" for key in page.post_ids]
        for post in view.posts:
            assert not post.likes
            assert not post.favorite
            assert not post.is_new
            assert post.index is None


async def test_push_binds_validated_media_to_actual_onebot_receipt(onebot, mocker, tmp_path):
    from nonebot_plugin_argot import data_source
    from nonebot_plugin_argot.matcher import argot_cmd
    from nonebot.adapters.onebot.v11 import Message, MessageSegment

    from nonebot_plugin_skland.config import config
    from nonebot_plugin_skland.services import channel_push
    from nonebot_plugin_skland.matcher import CHANNEL_AUDIO_ARGOT, CHANNEL_ILLUSTRATIONS_ARGOT

    bot, target, api = onebot
    cache = tmp_path / "argot.json"
    cache.write_text("[]", encoding="utf-8")
    mocker.patch.object(data_source, "JSON_FILE", cache)
    mocker.patch.object(config, "argot_expire", 89)
    render = mocker.patch.object(channel_push, "render_ark_channel", return_value=b"detail")
    image = "https://web.hycdn.cn/arknights/post-image/v1/picture.png"
    audio = "https://web.hycdn.cn/arknights/audio/sample.mp3"
    assets = [
        {"type": "image", "url": image},
        {"type": "image", "url": "https://invalid.example/image.png"},
        {"type": "music", "url": audio},
    ]
    pages = await channel_push.render_channel_push(*feed([{"id": "official-id", "type": "music", "assets": assets}]))
    assert render.await_args.args[0].detail
    assert render.await_args.args[0].push
    before = datetime.now()
    try:
        await channel_push.send_channel_push(target, pages)
        after = datetime.now()
        api.assert_awaited_once_with(
            bot, "send_msg", message_type="group", group_id=7788, message=Message(MessageSegment.image(b"detail"))
        )
        saved = await data_source.get_argots("23456")
        assert saved is not None
        assert [(argot.name, argot.command, argot.extra) for argot in saved] == [
            (CHANNEL_ILLUSTRATIONS_ARGOT, "img", {"sources": [image]}),
            (CHANNEL_AUDIO_ARGOT, "audio", {"source": audio}),
        ]
        for argot in saved:
            assert argot.expired_at is not None
            assert before + timedelta(seconds=89) <= argot.expired_at <= after + timedelta(seconds=89)
    finally:
        for command in ("img", "audio"):
            argot_cmd.command().shortcut(command, delete=True)


@pytest.mark.parametrize(("limit", "sizes"), [(16, [16, 1]), (4, [4, 4, 4, 4, 1])])
async def test_push_forwards_last_single_node_and_sends_other_scopes_individually(onebot, mocker, limit, sizes):
    from nonebot_plugin_alconna.uniseg import Target
    from nonebot.adapters.onebot.v11 import Message, MessageSegment

    from nonebot_plugin_skland.config import config
    from nonebot_plugin_skland.services import channel_push

    mocker.patch.object(config, "forward_image_limit", limit)
    bot, target, api = onebot
    images = [f"image-{i}".encode() for i in range(17)]
    mocker.patch.object(channel_push, "render_ark_channel", side_effect=images)
    pages = await channel_push.render_channel_push(*feed([{"id": str(i)} for i in range(129)]))
    for batch in channel_push.channel_push_batches(target, pages):
        await channel_push.send_channel_push(target, batch)
    assert [call.args for call in api.await_args_list] == [(bot, "send_group_forward_msg")] * len(sizes)
    nodes = [call.kwargs["messages"] for call in api.await_args_list]
    assert [len(batch) for batch in nodes] == sizes
    assert [node.data["content"] for batch in nodes for node in batch] == [
        Message(MessageSegment.image(image)) for image in images
    ]
    assert nodes[-1][0].data["nickname"] == "罗德岛动态频道 17/17"

    api.reset_mock()
    other = Target(target.id, self_id=bot.self_id, adapter=target.adapter)
    for batch in channel_push.channel_push_batches(other, pages):
        await channel_push.send_channel_push(other, batch)
    assert [call.kwargs["message"] for call in api.await_args_list] == [
        Message(MessageSegment.image(image)) for image in images
    ]


async def test_failed_delivery_propagates_but_local_argot_failure_does_not_retry(onebot, mocker):
    from nonebot_plugin_skland.services import channel_push

    _, target, api = onebot
    mocker.patch.object(channel_push, "render_ark_channel", return_value=b"detail")
    pages = await channel_push.render_channel_push(*feed([{"id": "empty"}]))
    bind = mocker.patch.object(channel_push, "add_argot_from_hook", side_effect=OSError("private data"))
    log = mocker.patch.object(channel_push, "logger")
    api.side_effect = [RuntimeError("offline"), {"message_id": 9876}]
    with pytest.raises(RuntimeError, match="offline"):
        await channel_push.send_channel_push(target, pages)
    bind.assert_not_awaited()
    await channel_push.send_channel_push(target, pages)
    assert api.await_count == 2
    assert bind.await_args.args[0] == "9876"
    assert [entry["command"] for entry in bind.await_args.args[1]] == ["img"]
    log.warning.assert_called_once()
    assert "private data" not in str(log.warning.call_args)


async def test_push_never_substitutes_a_different_bot_or_adapter(onebot):
    from nonebot_plugin_alconna.uniseg import Target

    from nonebot_plugin_skland.services.channel_push import ChannelPushPage, send_channel_push

    bot, target, api = onebot
    pages = [ChannelPushPage(b"news", ("id",))]
    offline = Target(target.id, adapter=target.adapter, self_id="404")
    with pytest.raises(KeyError):
        await send_channel_push(offline, pages)
    assert offline.self_id == "404"
    with pytest.raises(ValueError, match="适配器"):
        await send_channel_push(Target(target.id, adapter="other", self_id=bot.self_id), pages)
    api.assert_not_awaited()
