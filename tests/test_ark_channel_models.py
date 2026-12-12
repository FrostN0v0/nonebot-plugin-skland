import math

import pytest

_MEDIA = "https://web.hycdn.cn/arknights/communication_channel/"


@pytest.fixture
def channel_view(app):
    from nonebot.compat import type_validate_python

    from nonebot_plugin_skland.schemas.arknights.channel import ArkChannelPage, ArkChannelView, ArkChannelEmojis

    def build(*posts, emojis=None, has_more=False, page_index=2, offset=0, detail=False):
        page = type_validate_python(ArkChannelPage, {"posts": posts, "nextCursor": "opaque", "hasMore": has_more})
        emoji_map = type_validate_python(ArkChannelEmojis, {"emojis": emojis or {}})
        return ArkChannelView.from_page(
            page, emoji_map, page_index=page_index, favored=True, offset=offset, detail=detail
        )

    return build


@pytest.mark.parametrize("music_asset_type", ["music", "audio"])
def test_channel_projects_mixed_kinds_in_api_order(channel_view, music_asset_type):
    generated_cover = _MEDIA + "text-cover-render/render.png"
    music_cover = _MEDIA + "post-image/v1/cover-w800.jpg"
    view = channel_view(
        {
            "id": "text-1",
            "type": "text",
            "title": "Medical Department\n(Custom Location)",
            "content": "医疗部小提示：\n请定期检查应急药物箱。",
            "coverUrl": generated_cover,
            "coverAspectRatio": 1.5,
            "coverParams": {"type": "text", "textColor": "#1d4051", "fontSize": 64},
        },
        {
            "id": "pic-1",
            "type": "pic",
            "title": "出诊记录",
            "coverUrl": None,
            "coverAspectRatio": float("nan"),
            "assets": [
                {"type": "image", "url": "file:///oops.png"},
                {"type": "image", "url": _MEDIA + "post-image/v1/record.jpeg", "width": 640, "height": 480},
            ],
            "author": {"name": "医疗部门", "avatar": _MEDIA + "character-avatar/v1/portrait.png"},
            "displayParams": {"authorNameColor": "#5e5e5e"},
            "likedBy": [{"name": "博士"}, {}, {"name": "   "}, {"name": "阿米娅"}],
            "isFavorited": True,
            "isNew": True,
        },
        {
            "id": "music-1",
            "type": "music",
            "title": "今日点播",
            "assets": [{"type": music_asset_type, "name": "琴声", "url": "file:///song.ogg", "coverUrl": music_cover}],
        },
        {"id": "other-1", "type": "video", "title": "发来问候", "author": {"name": "凯尔希"}, "content": "早上好"},
        has_more=True,
        offset=3,
    )

    assert (view.page_index, view.has_more, view.favored) == (2, True, True)
    assert [post.index for post in view.posts] == [4, 5, 6, 7]
    assert [(post.kind, post.title) for post in view.posts] == [
        ("text", "Medical Department\n(Custom Location)"),
        ("pic", "出诊记录"),
        ("music", "今日点播"),
        ("text", "发来问候"),
    ]
    text, pic, music, unknown = view.posts
    assert text.cover_url == generated_cover
    assert text.cover_aspect_ratio == 1.5
    assert (text.cover_text_color, text.cover_font_size) == ("#1d4051", 64)
    assert [block.parts[0].text for block in text.body] == ["医疗部小提示：", "请定期检查应急药物箱。"]
    assert pic.cover_url == _MEDIA + "post-image/v1/record-w800.jpg"
    assert pic.cover_aspect_ratio == pytest.approx(4 / 3)
    assert pic.author_name == "医疗部门"
    assert pic.avatar_url == _MEDIA + "character-avatar/v1/portrait-w96.png"
    assert pic.author_color == "#5e5e5e"
    assert (pic.favorite, pic.is_new, pic.likes) == (True, True, ("博士", "阿米娅"))
    assert music.music_title == "琴声"
    assert music.cover_url == music_cover
    assert (unknown.author_name, unknown.body[0].parts[0].text) == ("凯尔希", "早上好")


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("text-cover/v1/note.png", "text-cover/v1/note-h1080.png"),
        ("legacy/text-covers/v1/note.png", "legacy/text-covers/v1/note-h1080.png"),
        ("legacy/images/v1/note.jpg", "legacy/images/v1/note-h1080.jpg"),
        ("text-cover/v2/note.png", "text-cover/v2/note.png"),
        ("other/v1/note.png", "other/v1/note.png"),
        ("post-image/v1/note.png?v=8", "post-image/v1/note.png?v=8"),
    ],
)
def test_channel_only_derives_recognized_v1_renditions(channel_view, path, expected):
    post = channel_view({"type": "text", "coverUrl": _MEDIA + path}).posts[0]
    assert post.cover_url == _MEDIA + expected


@pytest.mark.parametrize(
    ("cover_path", "expected_cover"),
    [
        ("post-image/v1/portrait-h1440.jpg", None),
        ("text-cover-render/distinct.png", "text-cover-render/distinct.png"),
        (None, None),
    ],
)
def test_channel_detail_keeps_illustrations_in_order_without_repeating_cover(channel_view, cover_path, expected_cover):
    portrait = _MEDIA + "post-image/v1/portrait.jpeg"
    landscape = _MEDIA + "post-image/v1/landscape.png"
    published = _MEDIA + "published/static.webp?v=8"
    view = channel_view(
        {
            "type": "pic",
            "coverUrl": _MEDIA + cover_path if cover_path else None,
            "displayParams": {"authorNameColor": "#dddddd", "detailAuthorNameColor": "#204060"},
            "assets": [
                {"type": "image", "url": portrait, "width": 2118, "height": 2824},
                {"type": "image", "coverUrl": _MEDIA + "post-image/v1/not-a-source.png"},
                {"type": "audio", "url": _MEDIA + "post-image/v1/not-an-image.png"},
                {"type": "image", "url": landscape, "width": 2000, "height": 1000},
                {"type": "image", "url": published, "width": float("inf"), "height": -1},
            ],
        },
        page_index=None,
        offset=6,
        detail=True,
    )

    assert view.detail
    assert view.page_index is None
    (post,) = view.posts
    assert post.index == 7
    assert post.cover_url == (_MEDIA + expected_cover if expected_cover else None)
    assert post.author_color == "#204060"
    assert [(image.source_url, image.preview_url, image.aspect_ratio) for image in post.illustrations] == [
        (portrait, _MEDIA + "post-image/v1/portrait-h1080.jpg", 0.75),
        (landscape, _MEDIA + "post-image/v1/landscape-w800.png", 2),
        (published, published, None),
    ]


@pytest.mark.parametrize(
    "cover_params",
    [
        ["unexpected"],
        {"type": "text", "textColor": "#ffffff;display:none", "fontSize": 97},
        {"type": "text", "textColor": {}, "fontSize": "64"},
        {"type": "music", "textColor": "#ffffff", "fontSize": 64},
    ],
)
def test_channel_ignores_invalid_text_cover_styles(channel_view, cover_params):
    (post,) = channel_view(
        {
            "type": "text",
            "title": "陆行舰短讯",
            "coverParams": cover_params,
            "displayParams": {"authorNameColor": "#888888", "detailAuthorNameColor": "red;display:none"},
        },
        detail=True,
    ).posts

    assert (post.title, post.cover_text_color, post.cover_font_size) == ("陆行舰短讯", None, None)
    assert post.author_color == "#888888"


def test_channel_preserves_whitespace_and_restores_structured_inline_format(channel_view):
    post = channel_view(
        {
            "type": "text",
            "content": "  医疗部\t <提醒>&  \r\n\r\n[center][c=#5e5e5e]**~~你好~~**[/c] :Pwly:[/center]\r\n",
        },
        emojis={"Pwly": _MEDIA + "emojis/v1/smile.png"},
    ).posts[0]

    first, blank, center, trailing = post.body
    assert not first.centered
    assert first.parts[0].text == "  医疗部\t <提醒>&  "
    assert not blank.parts
    assert not trailing.parts
    assert center.centered
    styled, space, emoji = center.parts
    assert (styled.text, styled.color, styled.bold, styled.strike) == ("你好", "#5e5e5e", True, True)
    assert space.text == " "
    assert emoji.text == ":Pwly:"
    assert emoji.emoji_url == _MEDIA + "emojis/v1/smile-w128.png"


def test_channel_preserves_unknown_and_unbalanced_markup_as_plain_text(channel_view):
    lines = (
        "  <img src=x onerror=alert(1)> [b]未知[/b] :missing: ",
        "[c=#12345]不是颜色[/c] [c=red;color:blue]无效[/c]",
        "[center]未闭合 **加粗未闭合 ~~删除未闭合",
        "前缀 [center]只支持整行[/center]",
        "[/center][/c]",
    )
    post = channel_view({"title": "<标题>", "content": "\n".join(lines)}).posts[0]
    assert post.title == "<标题>"
    assert ["".join(part.text for part in block.parts) for block in post.body] == list(lines)
    assert all(not block.centered for block in post.body)
    assert all(
        not (part.color or part.bold or part.strike or part.emoji_url) for block in post.body for part in block.parts
    )


@pytest.mark.parametrize(
    "unsafe_url",
    [
        "http://web.hycdn.cn/image.png",
        "https://web.hycdn.cn.evil.test/image.png",
        "https://web.hycdn.cn@evil.test/image.png",
        "https://evil.test@web.hycdn.cn/image.png",
        "https://web.hycdn.cn:8443/image.png",
        "https://web.hycdn.cn/../image.png",
        "https://web.hycdn.cn/%2e%2e/image.png",
        "https://web.hycdn.cn/not-an-image.html",
        "https://web.hycdn.cn\\@evil.test/image.png",
        "https://web.hycdn.cn/line\nfeed.png",
        "//web.hycdn.cn/image.png",
        "file:///secret.png",
        "data:image/png;base64,abc",
        "javascript:alert(1)",
        {"url": _MEDIA + "image.png"},
    ],
)
def test_channel_rejects_unsafe_media_but_retains_readable_content(channel_view, unsafe_url):
    post = channel_view(
        {
            "type": "music",
            "title": "今日点播",
            "content": "歌曲 :Pwly:",
            "coverUrl": unsafe_url,
            "coverAspectRatio": float("inf"),
            "assets": [
                {"type": "image", "url": unsafe_url},
                {"type": "music", "name": "琴声", "coverUrl": unsafe_url},
            ],
            "author": {"name": "医疗部门", "avatar": unsafe_url},
            "displayParams": {"authorNameColor": "#123456;background:red"},
        },
        emojis={"Pwly": unsafe_url},
    ).posts[0]

    assert (post.cover_url, post.avatar_url, post.author_color) == (None, None, None)
    assert not post.illustrations
    assert math.isfinite(post.cover_aspect_ratio)
    assert post.cover_aspect_ratio > 0
    assert post.title == "今日点播"
    assert post.author_name == "医疗部门"
    assert post.music_title == "琴声"
    assert "".join(part.text for part in post.body[0].parts) == "歌曲 :Pwly:"
    assert all(part.emoji_url is None for part in post.body[0].parts)
