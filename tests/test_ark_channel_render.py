import re
from io import BytesIO
from itertools import combinations
from contextlib import asynccontextmanager

import pytest
from PIL import Image
from playwright.async_api import Error, Route, async_playwright

CDN = "https://web.hycdn.cn/arknights/communication-channel/"


@pytest.fixture
async def chromium():
    async with async_playwright() as playwright:
        try:
            browser = await playwright.chromium.launch(channel="chromium")
        except Error as error:
            if "Executable doesn't exist" in str(error):
                pytest.skip("This regression requires an installed Chromium")
            raise
        try:
            yield browser
        finally:
            await browser.close()


@pytest.fixture
async def capture_channel(app, monkeypatch, chromium, tiny_png):
    from nonebot_plugin_skland import render

    gallery = BytesIO()
    Image.new("RGB", (20, 100), "#c45a42").save(gallery, format="PNG")
    gallery_png = gallery.getvalue()
    page = None

    async def local_image(route: Route):
        url = route.request.url
        if url.startswith("https://web.hycdn.cn/"):
            body = gallery_png if "/post-image/v1/" in url else tiny_png
            await route.fulfill(body=body, content_type="image/png")
        else:
            await route.abort()

    @asynccontextmanager
    async def open_test_page(html, *, template_path, wait_until, device_scale_factor, before_load, viewport, base_url):
        nonlocal page
        if page is not None:
            await page.close()
        page = await chromium.new_page(viewport=viewport, device_scale_factor=device_scale_factor)
        await page.route(re.compile(r"^https?://"), local_image)
        before_load(page)
        await page.goto(template_path, wait_until="load")
        await page.set_content(html, wait_until=wait_until)
        yield page

    async def capture(view):
        image = await render.render_ark_channel(view)
        assert page is not None
        return image, page

    monkeypatch.setattr(render, "open_html_page", open_test_page)
    yield capture
    if page is not None:
        await page.close()


async def inspect_long_image(page, image_bytes):
    sheet = page.locator(".ark-channel-page")
    frame, boxes = await sheet.evaluate(
        """sheet => [sheet.getBoundingClientRect().toJSON(),
                      Array.from(sheet.querySelectorAll('article'), card => card.getBoundingClientRect().toJSON())]"""
    )
    assert 0 < frame["width"] <= 760
    with Image.open(BytesIO(image_bytes)) as image:
        assert image.format == "JPEG"
        assert image.width == pytest.approx(frame["width"] * 1.5, abs=2)
        assert image.height == pytest.approx(frame["height"] * 1.5, abs=2)
        assert image.height <= 8000
    for box in boxes:
        assert frame["left"] < box["left"] < box["right"] < frame["right"]
        assert frame["top"] < box["top"] < box["bottom"] < frame["bottom"]
    for first, second in combinations(boxes, 2):
        horizontal = first["right"] <= second["left"] or second["right"] <= first["left"]
        vertical = first["bottom"] <= second["top"] or second["bottom"] <= first["top"]
        assert horizontal or vertical
    # Glyph ink can overhang its line box, but must not cross a clipping boundary.
    assert await sheet.locator(".ark-channel-copy > *").evaluate_all(
        """(parts, scale) => parts.every(part => {
            const box = part.getBoundingClientRect();
            const card = part.closest('article').getBoundingClientRect();
            const style = getComputedStyle(part);
            return box.left >= card.left && box.top >= card.top &&
                   Math.max(box.right, box.left + part.scrollWidth * scale) <= card.right &&
                   Math.max(box.bottom, box.top + part.scrollHeight * scale) <= card.bottom &&
                   (style.overflowX === 'visible' || part.scrollWidth === part.clientWidth) &&
                   (style.overflowY === 'visible' || part.scrollHeight === part.clientHeight);
        })""",
        frame["width"] / 760,
    )
    return boxes


@pytest.mark.asyncio
async def test_channel_screenshot_preserves_complete_posts_in_masonry(capture_channel):
    from nonebot.compat import type_validate_python

    from nonebot_plugin_skland.schemas.arknights.channel import ArkChannelPage, ArkChannelView, ArkChannelEmojis

    unsafe_title = '<img src="https://example.org/not-an-image" onerror="alert(1)">'
    long_paragraph = "送往罗德岛的明信片，还有很多路上的见闻。" * 26 + "最后一行也要保留。"
    posts = [
        {
            "id": "picture",
            "type": "pic",
            "title": unsafe_title,
            "coverUrl": f"{CDN}post/painting.png",
            "coverAspectRatio": 0.75,
            "content": f"[center][c=#5e5e5e]**~~岛上剪报~~**[/c] :Pwly:[/center]\n{long_paragraph}",
            "author": {"name": "絮雨"},
            "isFavorited": True,
        },
        {
            "id": "text",
            "type": "text",
            "title": "随手记",
            "content": "本期短讯",
            "coverUrl": f"{CDN}post/text-cover.png",
            "coverAspectRatio": 1.45,
            "coverParams": {"type": "text", "textColor": "#204060", "fontSize": 64},
        },
        {
            "id": "music",
            "type": "music",
            "title": "电台选曲",
            "assets": [{"type": "music", "name": "旅途", "coverUrl": f"{CDN}post/album.png"}],
        },
        {"id": "unknown", "type": "video", "title": "未见过的媒体类型", "content": "仍然显示正文"},
    ]
    view = ArkChannelView.from_page(
        type_validate_python(ArkChannelPage, {"posts": posts, "hasMore": True}),
        ArkChannelEmojis(emojis={"Pwly": f"{CDN}emojis/v1/emoji.png"}),
        page_index=2,
        favored=True,
        offset=8,
    )

    image, page = await capture_channel(view)
    picture, text, music, _ = await inspect_long_image(page, image)
    cards = page.locator("article")
    assert await cards.locator("h2").all_text_contents() == [unsafe_title, "随手记", "电台选曲", "未见过的媒体类型"]
    assert await cards.locator("header > span:first-child").all_text_contents() == ["Pic.", "Text.", "Music.", "Text."]
    assert await cards.locator(".ark-channel-card-index").all_text_contents() == ["#9", "#10", "#11", "#12"]
    categories = page.get_by_role("list", name="动态分类")
    tabs = categories.get_by_role("listitem")
    assert await tabs.all_inner_texts() == ["全部", "我的赞"]
    assert await categories.locator("[aria-current]").inner_text() == "我的赞"
    all_tab = await tabs.nth(0).bounding_box()
    favorite_tab = await tabs.nth(1).bounding_box()
    header = await page.locator(".ark-channel-header").bounding_box()
    assert all_tab is not None
    assert favorite_tab is not None
    assert header is not None
    assert all_tab["y"] == pytest.approx(favorite_tab["y"])
    assert favorite_tab["y"] + favorite_tab["height"] <= header["y"] + header["height"] < picture["top"]
    assert picture["left"] == pytest.approx(header["x"])
    assert text["right"] == pytest.approx(header["x"] + header["width"])
    caption = cards.nth(1).locator(".ark-channel-art h2")
    assert await caption.inner_text() == "随手记"
    assert await caption.evaluate("el => getComputedStyle(el).color") == "rgb(32, 64, 96)"
    assert await cards.nth(2).locator(".ark-channel-play").evaluate("img => img.naturalWidth") > 0
    assert await page.get_by_text("第 2 页", exact=True).is_visible()
    assert await page.get_by_text("旅途", exact=False).is_visible()
    assert await page.locator("button, audio, [onerror]").count() == 0
    assert await page.locator('img[alt=":Pwly:"]').evaluate("img => img.naturalWidth") > 0

    rich_part = await page.get_by_text("岛上剪报", exact=True).evaluate(
        """el => {
            const style = getComputedStyle(el);
            return [style.color, style.fontWeight, style.textDecorationLine,
                    getComputedStyle(el.parentElement).textAlign];
        }"""
    )
    assert rich_part == ["rgb(94, 94, 94)", "700", "line-through", "center"]

    assert picture["top"] == pytest.approx(text["top"])
    assert picture["right"] < text["left"]
    assert music["left"] == pytest.approx(text["left"])
    assert text["bottom"] < music["top"] < picture["bottom"]

    cover = await cards.nth(0).locator(f'img[src="{CDN}post/painting.png"]').bounding_box()
    title = await cards.nth(0).locator("h2").bounding_box()
    assert cover is not None
    assert title is not None
    assert cover["width"] / cover["height"] == pytest.approx(0.75, rel=0.01)
    assert cover["y"] + cover["height"] <= title["y"]
    paragraph = page.get_by_text(long_paragraph, exact=True).locator("xpath=..")
    scroll, visible, line_height, bottom = await paragraph.evaluate(
        """el => [el.scrollHeight, el.clientHeight,
                   parseFloat(getComputedStyle(el).lineHeight), el.getBoundingClientRect().bottom]"""
    )
    assert scroll == visible
    assert visible > 2 * line_height
    assert bottom <= picture["bottom"]


@pytest.mark.asyncio
async def test_channel_complete_list_renders_eight_posts_then_the_last_one(capture_channel):
    from nonebot.compat import type_validate_python

    from nonebot_plugin_skland.schemas.arknights.channel import ArkChannelPage, ArkChannelView, ArkChannelEmojis

    posts = [
        {
            "type": "pic",
            "title": f"陆行舰短讯 {index}",
            "content": f"短讯正文 {index}",
            "coverUrl": f"{CDN}post/notice-{index}.png",
            "coverAspectRatio": 0.65,
        }
        for index in range(1, 10)
    ]
    view = ArkChannelView.from_page(
        type_validate_python(ArkChannelPage, {"posts": posts, "hasMore": False}),
        ArkChannelEmojis(),
        page_index=None,
        favored=False,
    )

    expected = [(range(1, 9), "还有更多"), (range(9, 10), "已到末页")]
    for number, (sheet, (indices, status)) in enumerate(zip(view.full_list_pages(), expected, strict=True), 1):
        image, page = await capture_channel(sheet)
        await inspect_long_image(page, image)
        cards = page.locator("article")
        assert await page.get_by_text(f"第 {number} 页", exact=True).is_visible()
        assert await page.get_by_text(f"本页 {len(indices)} 条 · {status}", exact=True).is_visible()
        assert await page.get_by_role("list", name="动态分类").locator("[aria-current]").inner_text() == "全部"
        assert await cards.locator(".ark-channel-card-index").all_text_contents() == [f"#{i}" for i in indices]
        assert await cards.locator("h2").all_text_contents() == [f"陆行舰短讯 {i}" for i in indices]
        assert await cards.locator("p").all_text_contents() == [f"短讯正文 {i}" for i in indices]


@pytest.mark.asyncio
async def test_channel_scales_excessive_height_without_clipping_long_text(capture_channel):
    from nonebot.compat import type_validate_python

    from nonebot_plugin_skland.schemas.arknights.channel import ArkChannelPage, ArkChannelView, ArkChannelEmojis

    grapheme = "é"
    long_run = ("W" * 71 + grapheme * 2) * 150
    tail = "还有最后一段，不要漏掉。"
    title = "一封写给博士的长信，其标题也不能被封面裁掉。" * 12
    post = {
        "type": "text",
        "title": title,
        "content": f"[center][c=#5e5e5e]**~~{long_run}~~**[/c] :Pwly:[/center]\n{tail}",
    }
    view = ArkChannelView.from_page(
        type_validate_python(ArkChannelPage, {"posts": [post], "hasMore": False}),
        ArkChannelEmojis(emojis={"Pwly": f"{CDN}emojis/v1/emoji.png"}),
        page_index=2,
        favored=False,
        offset=11,
    )

    image, page = await capture_channel(view)
    await inspect_long_image(page, image)
    with Image.open(BytesIO(image)) as rendered:
        assert rendered.width < 1140
    assert await page.locator("article .ark-channel-card-index").inner_text() == "#12"
    assert await page.locator(".ark-channel-copy > h2").inner_text() == title
    part = page.locator("p.ark-channel-centered .ark-channel-strike")
    assert await part.inner_text() == long_run
    assert await part.evaluate("el => [getComputedStyle(el).fontWeight, getComputedStyle(el).color]") == [
        "700",
        "rgb(94, 94, 94)",
    ]
    assert await page.locator('img[alt=":Pwly:"]').evaluate("img => img.naturalWidth") > 0
    assert await page.get_by_text(tail, exact=True).is_visible()


@pytest.mark.asyncio
async def test_channel_detail_shows_every_tall_illustration_once_without_cropping(capture_channel):
    from nonebot.compat import type_validate_python

    from nonebot_plugin_skland.schemas.arknights.channel import ArkChannelPage, ArkChannelView, ArkChannelEmojis

    urls = [f"{CDN}post-image/v1/painting-{index}.png" for index in range(1, 7)]
    prose = ["沿途的风景。", "请查收最后一张素描。"]
    post = {
        "type": "pic",
        "title": "旅途画集",
        "content": "\n".join(prose),
        "author": {"name": "絮雨"},
        "displayParams": {"authorNameColor": "#ffffff", "detailAuthorNameColor": "#204060"},
        "coverUrl": urls[0],
        "assets": [{"type": "image", "url": url, "width": 400, "height": 2000} for url in urls],
    }
    view = ArkChannelView.from_page(
        type_validate_python(ArkChannelPage, {"posts": [post], "hasMore": False}),
        ArkChannelEmojis(),
        page_index=None,
        favored=True,
        offset=14,
        detail=True,
    )

    image, page = await capture_channel(view)
    await inspect_long_image(page, image)
    assert await page.get_by_text("动态详情", exact=True).is_visible()
    assert await page.locator("article .ark-channel-card-index").all_text_contents() == ["#15"]
    assert await page.locator("article .ark-channel-cover").count() == 0
    hero = await page.get_by_alt_text("插图 1", exact=True).bounding_box()
    author = page.locator(".ark-channel-author")
    profile = await author.bounding_box()
    assert hero is not None
    assert profile is not None
    assert hero["x"] + hero["width"] < profile["x"]
    assert hero["y"] < profile["y"] + profile["height"] < hero["y"] + hero["height"]
    assert await author.locator("span").evaluate("el => getComputedStyle(el).color") == "rgb(32, 64, 96)"
    assert await author.locator("span").all_text_contents() == ["絮雨"]
    assert await page.locator("article p").all_text_contents() == prose
    illustrations = await page.locator(".ark-channel-illustration img").evaluate_all(
        """images => images.map(img => [img.src, img.alt, img.naturalWidth, img.naturalHeight,
                                       img.getBoundingClientRect().height, getComputedStyle(img).objectFit])"""
    )
    assert [item[0] for item in illustrations] == [item.preview_url for item in view.posts[0].illustrations]
    assert [item[1] for item in illustrations] == [f"插图 {index}" for index in range(1, 7)]
    for _, _, width, height, painted_box_height, fit in illustrations:
        assert (width, height) == (20, 100)
        assert 400 < painted_box_height <= 565
        assert fit == "contain"


@pytest.mark.parametrize("detail", [True, False])
async def test_push_hides_personal_activity_without_changing_manual_views(capture_channel, detail):
    from nonebot.compat import type_validate_python

    from nonebot_plugin_skland.schemas.arknights.channel import ArkChannelPage, ArkChannelView, ArkChannelEmojis

    post = {
        "type": "text",
        "content": "公开短讯",
        "author": {"name": "频道作者"},
        "likedBy": [{"name": "私人点赞名单"}],
        "isNew": True,
        "isFavorited": True,
    }
    data = type_validate_python(ArkChannelPage, {"hasMore": False, "posts": [post]})
    for push in (True, False):
        view = ArkChannelView.from_page(data, ArkChannelEmojis(), page_index=1, favored=False, detail=detail, push=push)
        _, page = await capture_channel(view)
        assert await page.get_by_text("公开短讯", exact=True).is_visible()
        assert await page.get_by_text("频道作者", exact=True).is_visible()
        assert await page.locator(".ark-channel-page-meta strong").inner_text() == (
            "最新动态" if push else ("动态详情" if detail else "第 1 页")
        )
        assert await page.get_by_text("我的赞", exact=True).count() == int(not push and not detail)
        for selector in (".ark-channel-new", ".ark-channel-card-index", ".ark-channel-likes", "img[alt='已点赞']"):
            assert await page.locator(selector).count() == int(not push)
        assert await page.get_by_text("私人点赞名单", exact=True).count() == int(not push)
