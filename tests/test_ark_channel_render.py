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
        page = await chromium.new_page(viewport=viewport, device_scale_factor=device_scale_factor)
        await page.route(re.compile(r"^https?://"), local_image)
        before_load(page)
        await page.goto(template_path, wait_until="load")
        await page.set_content(html, wait_until=wait_until)
        yield page

    async def capture(view):
        images = await render.render_ark_channel(view)
        assert page is not None
        return images, page

    monkeypatch.setattr(render, "open_html_page", open_test_page)
    yield capture
    if page is not None:
        await page.close()


async def show_sheet(page, index, image_bytes):
    from nonebot_plugin_skland.image_cache import wait_for_page_resources

    await page.evaluate("index => window.showArkChannelPage(index)", index)
    await wait_for_page_resources(page, 5000)
    sheet = page.locator("#ark-channel-pages > .ark-channel-page")
    frame, boxes = await sheet.evaluate(
        """sheet => [sheet.getBoundingClientRect().toJSON(),
                      Array.from(sheet.querySelectorAll('article'), card => card.getBoundingClientRect().toJSON())]"""
    )
    assert frame["width"] == 760
    assert 0 < frame["height"] <= 1600
    with Image.open(BytesIO(image_bytes)) as image:
        assert image.format == "JPEG"
        assert image.width == 1140
        assert image.height == pytest.approx(frame["height"] * 1.5, abs=2)
        assert image.height <= 2400
    for box in boxes:
        assert frame["left"] < box["left"] < box["right"] < frame["right"]
        assert frame["top"] < box["top"] < box["bottom"] < frame["bottom"]
    for first, second in combinations(boxes, 2):
        horizontal = first["right"] <= second["left"] or second["right"] <= first["left"]
        vertical = first["bottom"] <= second["top"] or second["bottom"] <= first["top"]
        assert horizontal or vertical
    # Glyph ink can overhang its line box, but must not cross a clipping boundary.
    assert await sheet.locator(".ark-channel-copy > *").evaluate_all(
        """parts => parts.every(part => {
            const box = part.getBoundingClientRect();
            const card = part.closest('article').getBoundingClientRect();
            const style = getComputedStyle(part);
            return box.left >= card.left && box.top >= card.top &&
                   Math.max(box.right, box.left + part.scrollWidth) <= card.right &&
                   Math.max(box.bottom, box.top + part.scrollHeight) <= card.bottom &&
                   (style.overflowX === 'visible' || part.scrollWidth === part.clientWidth) &&
                   (style.overflowY === 'visible' || part.scrollHeight === part.clientHeight);
        })"""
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

    images, page = await capture_channel(view)
    assert len(images) == 1
    picture, text, music, _ = await show_sheet(page, 0, images[0])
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
async def test_channel_complete_list_packs_whole_cards_in_order_across_sheets(capture_channel):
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
        for index in range(1, 11)
    ]
    view = ArkChannelView.from_page(
        type_validate_python(ArkChannelPage, {"posts": posts, "hasMore": False}),
        ArkChannelEmojis(),
        page_index=None,
        favored=False,
    )

    images, page = await capture_channel(view)
    assert len(images) > 1
    cards = page.locator("article")
    indices, titles, paragraphs = [], [], []
    for sheet, image in enumerate(images):
        await show_sheet(page, sheet, image)
        assert await page.get_by_text("完整列表", exact=True).is_visible()
        assert await page.get_by_text(f"第 {sheet + 1} / {len(images)} 张", exact=True).is_visible()
        assert await page.get_by_role("list", name="动态分类").locator("[aria-current]").inner_text() == "全部"
        indices.extend(await cards.locator(".ark-channel-card-index").all_text_contents())
        titles.extend(await cards.locator("h2").all_text_contents())
        paragraphs.extend(await cards.locator("p").all_text_contents())
    assert indices == [f"#{i}" for i in range(1, 11)]
    assert titles == [f"陆行舰短讯 {i}" for i in range(1, 11)]
    assert paragraphs == [f"短讯正文 {i}" for i in range(1, 11)]


@pytest.mark.asyncio
async def test_channel_oversized_unbroken_rich_text_continues_without_losing_graphemes(capture_channel):
    from nonebot.compat import type_validate_python

    from nonebot_plugin_skland.schemas.arknights.channel import ArkChannelPage, ArkChannelView, ArkChannelEmojis

    grapheme = "é"
    long_run = ("W" * 71 + grapheme * 2) * 62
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

    images, page = await capture_channel(view)
    assert len(images) >= 3
    runs = []
    headings = []
    emoji_count = 0
    for index, image in enumerate(images):
        await show_sheet(page, index, image)
        assert await page.locator("article .ark-channel-card-index").inner_text() == "#12"
        assert await page.locator(".ark-channel-continuation").is_visible() == (index > 0)
        headings.extend(await page.locator(".ark-channel-copy > h2").all_text_contents())
        part = page.locator("p.ark-channel-centered .ark-channel-strike")
        if await part.count():
            assert await part.evaluate("el => [getComputedStyle(el).fontWeight, getComputedStyle(el).color]") == [
                "700",
                "rgb(94, 94, 94)",
            ]
            runs.extend(await part.all_text_contents())
        emoji = page.locator('img[alt=":Pwly:"]')
        if await emoji.count():
            assert await emoji.evaluate("img => img.naturalWidth") > 0
            emoji_count += 1
    assert "".join(headings) == title
    assert "".join(runs) == long_run
    assert sum(run.count(grapheme) for run in runs) == long_run.count(grapheme)
    assert emoji_count == 1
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

    images, page = await capture_channel(view)
    assert len(images) >= 3
    illustrations = []
    texts = []
    authors = []
    for index, image in enumerate(images):
        await show_sheet(page, index, image)
        assert await page.get_by_text("动态详情", exact=True).is_visible()
        assert await page.locator("article").count() == 1
        assert await page.locator("article .ark-channel-card-index").inner_text() == "#15"
        assert await page.locator("article .ark-channel-cover").count() == 0
        if index == 0:
            hero = await page.get_by_alt_text("插图 1", exact=True).bounding_box()
            author = page.locator(".ark-channel-author")
            profile = await author.bounding_box()
            assert hero is not None
            assert profile is not None
            assert hero["x"] + hero["width"] < profile["x"]
            assert hero["y"] < profile["y"] + profile["height"] < hero["y"] + hero["height"]
            assert await author.locator("span").evaluate("el => getComputedStyle(el).color") == "rgb(32, 64, 96)"
        texts.extend(await page.locator("article p").all_text_contents())
        authors.extend(await page.locator(".ark-channel-author > span").all_text_contents())
        illustrations.extend(
            await page.locator(".ark-channel-illustration img").evaluate_all(
                """images => images.map(img => [img.src, img.alt, img.naturalWidth, img.naturalHeight,
                                               img.getBoundingClientRect().height, getComputedStyle(img).objectFit])"""
            )
        )
    assert texts == prose
    assert authors == ["絮雨"]
    assert [item[0] for item in illustrations] == [item.preview_url for item in view.posts[0].illustrations]
    assert [item[1] for item in illustrations] == [f"插图 {index}" for index in range(1, 7)]
    for _, _, width, height, painted_box_height, fit in illustrations:
        assert (width, height) == (20, 100)
        assert 400 < painted_box_height <= 565
        assert fit == "contain"
