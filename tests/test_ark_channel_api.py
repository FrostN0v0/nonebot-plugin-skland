import json
import asyncio

import httpx
import pytest

_CDN = "https://web.hycdn.cn/arknights/communication_channel/"
_POST_IMAGES = _CDN + "post-image/v1/"


def _envelope(data):
    return httpx.Response(200, json={"code": 0, "data": data})


@pytest.fixture
def channel_api(app, mocker):
    from nonebot_plugin_skland.api import get_ark_channel

    client_type = httpx.AsyncClient

    def install(respond, *, grant_error=False, credentials=None, fail_at=None, failure=None):
        exchanges = []
        expected = credentials or {"uid": "selected-uid", "access_token": "account-secret"}

        def dispatch(request: httpx.Request):
            host, path = request.url.host, request.url.path
            if host == "as.hypergryph.com" and path == "/user/oauth2/v2/grant":
                exchanges.append("grant")
                assert request.method == "POST"
                assert "Authorization" not in request.headers
                assert json.loads(request.content) == {
                    "appCode": "be36d44aa36bfb5b",
                    "token": expected["access_token"],
                    "type": 1,
                }
                if fail_at == "grant":
                    return failure
                if grant_error:
                    return httpx.Response(200, json={"status": 1, "msg": "account-secret rejected"})
                return httpx.Response(200, json={"status": 0, "data": {"token": "web-secret"}})
            if host == "binding-api-account-prod.hypergryph.com" and path == "/account/binding/v1/u8_token_by_uid":
                exchanges.append("role")
                assert request.method == "POST"
                assert "Authorization" not in request.headers
                assert json.loads(request.content) == {"uid": expected["uid"], "token": "web-secret"}
                if fail_at == "role":
                    return failure
                return httpx.Response(200, json={"status": 0, "data": {"token": "u8-secret"}})
            assert host == "ak-webview.hypergryph.com"
            endpoint = path.removeprefix("/sub-server/communication-channel/api/")
            if endpoint == "auth/token":
                exchanges.append("channel")
                assert request.method == "POST"
                assert "Authorization" not in request.headers
                assert json.loads(request.content) == {"token": "u8-secret"}
                if fail_at == "channel":
                    return failure
                return _envelope({"accessToken": "channel-secret"})
            assert request.method == "GET"
            assert endpoint in ("posts", "emojis")
            assert request.headers["Authorization"] == "Bearer channel-secret"
            return respond(endpoint, request.url.params)

        transport = httpx.MockTransport(dispatch)
        mocker.patch.object(
            httpx, "AsyncClient", side_effect=lambda **kwargs: client_type(transport=transport, **kwargs)
        )
        return exchanges

    async def call(**kwargs):
        return await get_ark_channel(uid="selected-uid", access_token="account-secret", **kwargs)

    return install, call


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("options", "expected_ids", "offset", "expected_cursors"),
    [
        ({"page_index": None}, ["first", "second", "third"], 0, [None, "opaque +/=", "after-empty"]),
        ({"page_index": 1}, ["first"], 0, [None]),
        ({"page_index": 3}, ["second", "third"], 1, [None, "opaque +/=", "after-empty"]),
        ({"post_index": 1}, ["first"], 0, [None]),
        ({"post_index": 2}, ["second"], 1, [None, "opaque +/=", "after-empty"]),
        ({"post_index": 3}, ["third"], 2, [None, "opaque +/=", "after-empty"]),
        ({"post_index": 4}, None, None, [None, "opaque +/=", "after-empty"]),
    ],
)
async def test_channel_selects_favorites_across_short_and_empty_pages(
    channel_api, options, expected_ids, offset, expected_cursors
):
    install, call = channel_api
    cursors = []
    emoji_gets = []
    pages = {
        None: {"posts": [{"id": "first"}], "hasMore": True, "nextCursor": "opaque +/="},
        "opaque +/=": {"posts": [], "hasMore": True, "nextCursor": "after-empty"},
        "after-empty": {"posts": [{"id": "second"}, {"id": "third"}], "hasMore": False, "nextCursor": "stale"},
    }

    def respond(endpoint, params):
        if endpoint == "emojis":
            assert cursors == expected_cursors
            emoji_gets.append(endpoint)
            return _envelope({"emojis": {"smile": _CDN + "emojis/v1/smile.png"}})
        assert params["category"] == "favorites"
        assert params["limit"] == "8"
        cursor = params.get("cursor")
        cursors.append(cursor)
        return _envelope(pages[cursor])

    exchanges = install(respond)
    result = await call(favored=True, **options)

    assert exchanges == ["grant", "role", "channel"]
    assert cursors == expected_cursors
    if expected_ids is None:
        assert result is None
        assert not emoji_gets
    else:
        assert result is not None
        page, emojis, actual_offset = result
        assert [post.id for post in page.posts] == expected_ids
        assert actual_offset == offset
        assert emoji_gets == ["emojis"]
        assert "smile" in emojis.emojis
        assert page.hasMore is (options.get("page_index") == 1)


@pytest.mark.asyncio
async def test_channel_stops_on_final_page_even_when_a_cursor_is_present(channel_api):
    install, call = channel_api
    cursors = []

    def respond(endpoint, params):
        assert endpoint == "posts"
        assert params["category"] == "all"
        cursors.append(params.get("cursor"))
        return _envelope({"posts": [], "hasMore": False, "nextCursor": "stale"})

    install(respond)
    assert await call(page_index=2) is None
    assert cursors == [None]


@pytest.mark.asyncio
@pytest.mark.parametrize("page_index", [1, None])
async def test_channel_empty_list_does_not_fetch_emojis(channel_api, page_index):
    install, call = channel_api

    def respond(endpoint, params):
        assert endpoint == "posts"
        assert params["category"] == "all"
        return _envelope({"posts": [], "hasMore": False})

    install(respond)
    result = await call(page_index=page_index)

    assert result is not None
    page, emojis, offset = result
    assert not page.posts
    assert not emojis.emojis
    assert offset == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("next_page", [{"posts": []}, {"posts": [], "hasMore": "false"}])
async def test_channel_does_not_publish_incomplete_all_result(channel_api, next_page):
    from nonebot_plugin_skland.exception import RequestException

    install, call = channel_api

    def respond(endpoint, params):
        assert endpoint == "posts"
        if params.get("cursor") is None:
            return _envelope({"posts": [{"id": "incomplete"}], "hasMore": True, "nextCursor": "second"})
        return _envelope(next_page)

    install(respond)
    with pytest.raises(RequestException, match="频道数据格式错误"):
        await call(page_index=None)


@pytest.mark.asyncio
@pytest.mark.parametrize("invalid_cursor", [None, "repeated"])
@pytest.mark.parametrize("options", [{"page_index": None}, {"page_index": 3}, {"post_index": 3}])
async def test_channel_rejects_missing_and_cyclic_cursors(channel_api, invalid_cursor, options):
    from nonebot_plugin_skland.exception import RequestException

    install, call = channel_api
    cursors = []

    def respond(endpoint, params):
        assert endpoint == "posts"
        cursors.append(params.get("cursor"))
        return _envelope({"posts": [{"id": "partial"}], "hasMore": True, "nextCursor": invalid_cursor})

    install(respond)
    with pytest.raises(RequestException, match="分页游标未推进"):
        await call(**options)
    assert cursors == ([None] if invalid_cursor is None else [None, "repeated"])


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["redirect", "unauthorized", "invalid-json", "invalid-model", "grant"])
async def test_channel_read_errors_never_include_credentials(channel_api, failure):
    from nonebot_plugin_skland.exception import LoginException, RequestException

    install, call = channel_api

    def respond(endpoint, _):
        assert endpoint == "posts"
        assert failure != "grant"
        if failure == "redirect":
            return httpx.Response(302, headers={"Location": "https://example.com/?token=channel-secret"})
        if failure == "unauthorized":
            return httpx.Response(401, json={"code": 1001, "msg": "channel-secret rejected"})
        if failure == "invalid-json":
            return httpx.Response(200, text="channel-secret")
        return _envelope({"posts": "channel-secret", "hasMore": False})

    install(respond, grant_error=failure == "grant")
    expected = LoginException if failure in ("grant", "unauthorized") else RequestException
    with pytest.raises(expected) as error:
        await call()
    assert "secret" not in str(error.value)
    assert "example.com" not in str(error.value)


@pytest.fixture
def poll(channel_api):
    from nonebot_plugin_skland.api.channel import ChannelFeedClient

    feed = ChannelFeedClient()

    async def fetch(known_ids=None):
        return await feed.fetch(uid="selected-uid", access_token="account-secret", known_ids=known_ids)

    return fetch


@pytest.mark.asyncio
async def test_feed_reads_all_pages_and_fetches_emojis_only_for_new_ids(channel_api, poll):
    install, _ = channel_api
    reads = []

    def respond(endpoint, params):
        if endpoint == "emojis":
            reads.append(endpoint)
            return _envelope({"emojis": {"smile": _CDN + "emojis/v1/smile.png"}})
        assert params["category"] == "all"
        assert params["limit"] == "8"
        cursor = params.get("cursor")
        reads.append(cursor)
        if cursor is None:
            return _envelope({"posts": [{"id": "old", "title": "first"}], "hasMore": True, "nextCursor": "a +/="})
        if cursor == "a +/=":
            return _envelope({"posts": [], "hasMore": True, "nextCursor": "last"})
        assert cursor == "last"
        return _envelope({"posts": [{"id": "old"}, {"id": "new"}, {"id": "new"}], "hasMore": False})

    exchanges = install(respond)
    for known_ids in (None, {"old", "new"}, {"old"}, set()):
        page, emojis = await poll(known_ids)
        assert [(post.id, post.title) for post in page.posts] == [("old", "first"), ("new", None)]
        assert not page.hasMore
        assert page.nextCursor is None
        assert ("smile" in emojis.emojis) is (known_ids is not None and "new" not in known_ids)
    pages = [None, "a +/=", "last"]
    assert reads == pages * 3 + ["emojis", *pages, "emojis"]
    assert exchanges == ["grant", "role", "channel"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "last",
    [
        {"posts": [{}], "hasMore": False},
        {"posts": [{"id": ""}], "hasMore": False},
        {"posts": [{"id": "  "}], "hasMore": False},
        {"posts": [{"id": True}], "hasMore": False},
        {"posts": [], "hasMore": True},
        {"posts": [], "hasMore": True, "nextCursor": "again"},
        {"posts": []},
    ],
)
async def test_feed_rejects_incomplete_snapshots_before_emojis(channel_api, poll, last):
    from nonebot_plugin_skland.exception import RequestException

    install, _ = channel_api

    def respond(endpoint, params):
        assert endpoint == "posts"
        if "cursor" not in params:
            return _envelope({"posts": [{"id": "partial"}], "hasMore": True, "nextCursor": "again"})
        return _envelope(last)

    install(respond)
    with pytest.raises(RequestException):
        await poll(set())


@pytest.mark.asyncio
async def test_feed_does_not_share_manual_bearers_or_reuse_previous_credentials(channel_api):
    from nonebot_plugin_skland.api.channel import ChannelFeedClient

    install, manual = channel_api
    feed = ChannelFeedClient()
    credentials = {"uid": "selected-uid", "access_token": "account-secret"}

    def respond(endpoint, params):
        assert endpoint == "posts"
        return _envelope({"posts": [], "hasMore": False})

    exchanges = install(respond, credentials=credentials)
    await feed.fetch(**credentials, known_ids=None)
    await manual()
    await manual()
    await feed.fetch(**credentials, known_ids=set())
    assert exchanges == ["grant", "role", "channel"] * 3
    for field, value in (("uid", "other-uid"), ("access_token", "new-secret"), ("access_token", "account-secret")):
        exchanges.clear()
        credentials[field] = value
        await feed.fetch(**credentials, known_ids=set())
        assert exchanges == ["grant", "role", "channel"]


@pytest.mark.asyncio
@pytest.mark.parametrize("expired_at", ["second", "emojis"])
async def test_feed_restarts_from_first_page_after_expiry(channel_api, poll, expired_at):
    install, _ = channel_api
    reads = []

    def respond(endpoint, params):
        stage = params.get("cursor", "first") if endpoint == "posts" else "emojis"
        reads.append(stage)
        if stage == expired_at and reads.count(stage) == 1:
            return httpx.Response(200, json={"code": 1001, "msg": "channel-secret expired"})
        if stage == "emojis":
            return _envelope({"emojis": {}})
        if stage == "second":
            return _envelope({"posts": [], "hasMore": False})
        return _envelope({"posts": [{"id": str(reads.count("first"))}], "hasMore": True, "nextCursor": "second"})

    exchanges = install(respond)
    page, _ = await poll(set())
    assert [post.id for post in page.posts] == ["2"]
    cycle = ["first", "second", "emojis"]
    assert reads == cycle[: cycle.index(expired_at) + 1] + cycle
    assert exchanges == ["grant", "role", "channel"] * 2


@pytest.mark.asyncio
async def test_feed_replaces_cached_bearer_only_once_and_discards_rejected_replacement(channel_api, poll):
    from nonebot_plugin_skland.exception import LoginException

    install, _ = channel_api
    responses = iter([200, 401, 401, 200])

    def respond(endpoint, params):
        if next(responses) == 401:
            return httpx.Response(401, text="channel-secret expired")
        return _envelope({"posts": [], "hasMore": False})

    exchanges = install(respond)
    await poll()
    with pytest.raises(LoginException) as error:
        await poll()
    assert "secret" not in str(error.value)
    assert exchanges == ["grant", "role", "channel"] * 2
    await poll()
    assert exchanges == ["grant", "role", "channel"] * 3


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["grant", "role", "channel", "posts"])
@pytest.mark.parametrize("failure", ["rejection", "rate-limit", "server", "invalid-json", "malformed"])
async def test_feed_separates_rejection_from_service_and_protocol_errors(channel_api, poll, stage, failure):
    from nonebot_plugin_skland.exception import LoginException, RequestException

    install, _ = channel_api
    status = {"rate-limit": 429, "server": 503}.get(failure, 200)
    payload = {"status": 1, "code": 1001, "msg": "account-secret"}
    if failure == "malformed":
        payload = {"status": False, "code": False, "data": {"token": "account-secret"}}
    response = httpx.Response(status, text="account-secret" if failure == "invalid-json" else json.dumps(payload))
    exchanges = install(lambda *_: response, fail_at=stage, failure=response)
    expected = LoginException if failure == "rejection" else RequestException
    with pytest.raises(expected) as error:
        await poll()
    assert "secret" not in str(error.value)
    assert exchanges.count("grant") == (2 if stage == "posts" and failure == "rejection" else 1)


@pytest.mark.asyncio
async def test_feed_transport_error_does_not_leak_or_refresh_credentials(channel_api, poll):
    from nonebot_plugin_skland.exception import RequestException

    install, _ = channel_api

    def respond(endpoint, params):
        raise httpx.ReadTimeout("channel-secret")

    exchanges = install(respond)
    with pytest.raises(RequestException) as error:
        await poll()
    assert "secret" not in str(error.value)
    assert exchanges == ["grant", "role", "channel"]


class _UnreadImageBody(httpx.AsyncByteStream):
    def __init__(self):
        self.closed = False

    def __aiter__(self):
        pytest.fail("Image availability probes must not read response bodies")

    async def aclose(self):
        self.closed = True


@pytest.mark.asyncio
async def test_channel_probes_sendable_illustrations_without_credentials_or_download(app, mocker):
    from nonebot_plugin_skland.api import resolve_ark_channel_illustrations

    raw = _POST_IMAGES + "raw.jpeg"
    portrait = _POST_IMAGES + "portrait.png"
    portrait_hd = _POST_IMAGES + "portrait-h1440.png"
    existing_rendition = _POST_IMAGES + "render-w800.png"
    rendition_hd = _POST_IMAGES + "render-h1440.png"
    bad_mime = _POST_IMAGES + "bad-mime.jpg"
    oversized = _POST_IMAGES + "oversized.png"
    oversized_hd = _POST_IMAGES + "oversized-h1440.png"
    unknown_size = _CDN + "published/unknown-size.png"
    bad_mime_hd = _POST_IMAGES + "bad-mime-h1440.jpg"
    redirects = _CDN + "published/redirect.png"
    timeout = _CDN + "published/timeout.png"
    static = _CDN + "published/illustration.png?v=2"
    extra = [_POST_IMAGES + f"extra{i}.png" for i in range(6)]
    unsafe = "https://web.hycdn.cn@untrusted.test/image.png"
    sources = [portrait, raw, existing_rendition, bad_mime, redirects, timeout, static, oversized, unknown_size, *extra]
    streams = []
    probes = []
    active = peak = 0
    responses = {
        portrait: (403, "image/png"),
        portrait_hd: (206, "image/png"),
        raw: (200, "Image/JPEG; charset=binary"),
        rendition_hd: (206, "image/png"),
        bad_mime: (206, "text/html"),
        bad_mime_hd: (404, "image/jpeg"),
        redirects: (302, "image/png"),
        static: (206, "image/png"),
        oversized: (206, "image/png"),
        oversized_hd: (206, "image/png"),
        unknown_size: (206, "image/png"),
        **dict.fromkeys(extra, (206, "image/png")),
    }

    async def dispatch(request: httpx.Request):
        nonlocal active, peak
        assert request.url.host == "web.hycdn.cn"
        assert request.method == "GET"
        assert request.headers["Range"] == "bytes=0-0"
        assert not {"authorization", "cookie", "proxy-authorization", "referer"}.intersection(request.headers)
        url = str(request.url)
        probes.append(url)
        active += 1
        peak = max(peak, active)
        try:
            await asyncio.sleep(0)
            if url == timeout:
                raise httpx.ReadTimeout("wire error with private URL", request=request)
            status, content_type = responses[url]
            stream = _UnreadImageBody()
            size = {oversized: "5000001", oversized_hd: "5000000", unknown_size: "*"}.get(url, "1000")
            streams.append(stream)
            return httpx.Response(
                status,
                stream=stream,
                headers={
                    "Content-Type": content_type,
                    "Content-Range": f"bytes 0-0/{size}",
                    "Content-Length": size if status == 200 else "1",
                    "Location": "https://untrusted.test/image.png",
                    "Set-Cookie": "probe=private",
                },
            )
        finally:
            active -= 1

    client_type = httpx.AsyncClient
    transport = httpx.MockTransport(dispatch)
    mocker.patch.object(httpx, "AsyncClient", side_effect=lambda **kwargs: client_type(transport=transport, **kwargs))
    images = await resolve_ark_channel_illustrations([*sources, unsafe])

    assert images == [portrait_hd, raw, rendition_hd, None, None, None, static, oversized_hd, None, *extra, None]
    assert sorted(probes) == sorted(
        [*(url for url in sources if url != existing_rendition), portrait_hd, bad_mime_hd, rendition_hd, oversized_hd]
    )
    assert probes.index(portrait) < probes.index(portrait_hd)
    assert 1 < peak < len(sources)
    assert all(stream.closed for stream in streams)


@pytest.mark.parametrize(
    ("status", "content_type", "length", "body", "expected"),
    [
        (200, "audio/mpeg", "6", b"ID3abc", b"ID3abc"),
        (200, "audio/mpeg; charset=binary", None, b"ID3" + b"x" * 13, b"ID3" + b"x" * 13),
        (302, "audio/mpeg", None, b"ID3abc", None),
        (206, "audio/mpeg", None, b"ID3abc", None),
        (200, "text/html", None, b"<html>", None),
        (200, "audio/mpeg", "17", b"ID3abc", None),
        (200, "audio/mpeg", None, b"ID3" + b"x" * 14, None),
        (200, "audio/mpeg", None, b"", None),
    ],
)
async def test_channel_downloads_only_bounded_official_audio(app, mocker, status, content_type, length, body, expected):
    from nonebot_plugin_skland.api import channel

    url = _CDN + "post-audio/v1/music.mp3"

    def dispatch(request: httpx.Request):
        assert str(request.url) == url
        assert request.method == "GET"
        assert not {"authorization", "cookie", "proxy-authorization", "referer", "range"}.intersection(request.headers)
        headers = {"content-type": content_type, "location": "https://untrusted.test/music.mp3"}
        if length is not None:
            headers["content-length"] = length
        return httpx.Response(status, stream=httpx.ByteStream(body), headers=headers)

    client_type = httpx.AsyncClient
    transport = httpx.MockTransport(dispatch)
    mocker.patch.object(httpx, "AsyncClient", side_effect=lambda **kwargs: client_type(transport=transport, **kwargs))
    mocker.patch.object(channel, "_AUDIO_SEND_MAX_BYTES", 16)

    assert await channel.download_ark_channel_audio("https://web.hycdn.cn@untrusted.test/music.mp3") is None
    assert await channel.download_ark_channel_audio(url) == expected
