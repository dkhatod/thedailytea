"""The `youtube` plugin (ADR-0046). No real network.

The feed and the two pages are trimmed recordings of the real thing
(`fixtures/youtube/`, 2026-11-05). The Data API is faked by path, with
answers shaped like Google's documented resources.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from app.composition.versions import content_hash
from app.plugins.host import PluginHost
from app.plugins.sdk import TypedFailure
from app.services.ingest import HostContext
from tests.feeds import REPO_ROOT

FIXTURES = Path(__file__).parent / "fixtures" / "youtube"
FEED = (FIXTURES / "channel_feed.xml").read_bytes()
HANDLE_PAGE = (FIXTURES / "handle_page.html").read_bytes()
WATCH_PAGE = (FIXTURES / "watch_page.html").read_bytes()
CHANNEL = "UCBJycsmduvYEL83R_U4JriQ"
SHORTS = {"ai1gIWacf0I"}
NOW = datetime(2026, 11, 9, 12, 0, tzinfo=UTC)
# A placeholder, deliberately unlike a real key (`AIza…`): gitleaks flags
# high-entropy values assigned to KEY-like names, and so it should.
KEY = "fake-key-fake-key"
FEED_IDS = ["g6Die8gVFn0", "2reQut8WNGc", "ai1gIWacf0I"]


def api_video(video_id: str, **snippet: object) -> dict:
    return {
        "id": video_id,
        "snippet": {
            "publishedAt": "2026-11-03T14:01:31Z",
            "channelId": CHANNEL,
            "channelTitle": "Marques Brownlee",
            "title": f"Title {video_id}",
            "description": "First line.\n\nSecond paragraph\nwraps.",
            "thumbnails": {
                "high": {
                    "url": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
                    "width": 480,
                    "height": 360,
                },
                "maxres": {
                    "url": f"https://i.ytimg.com/vi/{video_id}/maxresdefault.jpg",
                    "width": 1280,
                    "height": 720,
                },
            },
            "tags": ["iPad", "review"],
            "categoryId": "28",
            "liveBroadcastContent": "none",
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
            **snippet,
        },
        "contentDetails": {
            "duration": "PT14M7S",
            "dimension": "2d",
            "definition": "hd",
            "caption": "true",
            "licensedContent": True,
            "projection": "rectangular",
        },
        "statistics": {"viewCount": "8897865", "likeCount": "108632", "commentCount": "9120"},
        "status": {
            "privacyStatus": "public",
            "license": "youtube",
            "embeddable": True,
            "madeForKids": False,
        },
        "topicDetails": {"topicCategories": ["https://en.wikipedia.org/wiki/Technology"]},
        "recordingDetails": {},
    }


CHANNEL_RESOURCE = {
    "id": CHANNEL,
    "snippet": {
        "title": "Marques Brownlee",
        "customUrl": "@mkbhd",
        "description": "MKBHD",
        "country": "US",
    },
    "statistics": {
        "subscriberCount": "20000000",
        "videoCount": "1800",
        "viewCount": "5000000000",
        "hiddenSubscriberCount": False,
    },
    "contentDetails": {"relatedPlaylists": {"uploads": "UUBJycsmduvYEL83R_U4JriQ"}},
    "brandingSettings": {"channel": {"keywords": "tech reviews"}},
}


class FakeYouTube:
    """Answers the feed, the pages, the Shorts check and the Data API by path.

    `api` overrides map an API method name (`channels`, `videos`, ...) to a
    response; `feed` replaces the feed answer. Every request is recorded with
    its headers so the key's whereabouts can be checked.
    """

    def __init__(self, *, feed: httpx.Response | None = None, **api: httpx.Response) -> None:
        self.feed = feed
        self.api = api
        self.requests: list[httpx.Request] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        url = request.url
        if url.host == "www.googleapis.com":
            method = url.path.rsplit("/", 1)[-1]
            if method in self.api:
                return self.api[method]
            return self.answer_api(method, dict(url.params))
        assert url.host == "www.youtube.com", url
        if url.path.startswith("/shorts/"):
            video_id = url.path.removeprefix("/shorts/")
            if video_id in SHORTS:
                return httpx.Response(200)
            return httpx.Response(
                303, headers={"Location": f"https://www.youtube.com/watch?v={video_id}"}
            )
        if url.path == "/feeds/videos.xml":
            return self.feed or httpx.Response(200, content=FEED)
        if url.path == "/watch":
            return httpx.Response(200, content=WATCH_PAGE)
        if url.path in ("/@mkbhd", "/c/mkbhd", "/user/marquesbrownlee"):
            return httpx.Response(200, content=HANDLE_PAGE)
        return httpx.Response(404)

    def answer_api(self, method: str, params: dict[str, str]) -> httpx.Response:
        if method == "channels":
            return httpx.Response(200, json={"items": [CHANNEL_RESOURCE]})
        if method == "playlistItems":
            count = int(params["maxResults"])
            ids = [f"vid{n:08d}" for n in range(count)]
            return httpx.Response(
                200, json={"items": [{"contentDetails": {"videoId": i}} for i in ids]}
            )
        if method == "videos":
            ids = params["id"].split(",")
            return httpx.Response(200, json={"items": [api_video(i) for i in ids]})
        if method == "videoCategories":
            return httpx.Response(
                200, json={"items": [{"id": "28", "snippet": {"title": "Science & Technology"}}]}
            )
        return httpx.Response(404)

    def ctx(self) -> HostContext:
        transport = httpx.MockTransport(self.handler)
        client = httpx.AsyncClient(transport=transport, follow_redirects=True)
        return HostContext(http=client, now=lambda: NOW)

    def paths(self) -> list[str]:
        return [f"{r.method} {r.url.host}{r.url.path}" for r in self.requests]


@pytest.fixture(scope="module")
def youtube():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "youtube").module


def by_id(result) -> dict[str, dict]:
    assert isinstance(result, list), result
    return {item["external_id"]: item for item in result}


# --- Without a key: the public feed ---------------------------------------------------


@pytest.mark.parametrize(
    ("url", "pages"),
    [
        ("https://www.youtube.com/channel/" + CHANNEL, []),
        ("https://www.youtube.com/@mkbhd", ["GET www.youtube.com/@mkbhd"]),
        ("https://www.youtube.com/c/mkbhd", ["GET www.youtube.com/c/mkbhd"]),
        (
            "https://www.youtube.com/user/marquesbrownlee",
            ["GET www.youtube.com/user/marquesbrownlee"],
        ),
        ("https://www.youtube.com/watch?v=g6Die8gVFn0", ["GET www.youtube.com/watch"]),
    ],
)
async def test_every_channel_link_reaches_the_channel_feed(youtube, url, pages) -> None:
    web = FakeYouTube()
    items = by_id(await youtube.fetch(web.ctx(), {"url": url}))
    assert sorted(items) == sorted(f"yt:video:{i}" for i in FEED_IDS)
    feeds = [r for r in web.requests if r.url.path == "/feeds/videos.xml"]
    assert [str(r.url) for r in feeds] == [
        f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL}"
    ]
    assert [p for p in web.paths() if "shorts" not in p and "feeds" not in p] == pages


async def test_a_playlist_reads_its_own_feed(youtube) -> None:
    web = FakeYouTube()
    await youtube.fetch(
        web.ctx(),
        {"url": "https://www.youtube.com/playlist?list=PLBsP89CPrMeM2MmF4suOeT0vsic9nEC2Y"},
    )
    feed = next(r for r in web.requests if r.url.path == "/feeds/videos.xml")
    assert str(feed.url).endswith("?playlist_id=PLBsP89CPrMeM2MmF4suOeT0vsic9nEC2Y")


async def test_a_feed_video_keeps_everything_the_feed_says(youtube) -> None:
    web = FakeYouTube()
    item = by_id(await youtube.fetch(web.ctx(), {"url": "https://www.youtube.com/@mkbhd"}))[
        "yt:video:g6Die8gVFn0"
    ]
    assert item["type"] == "video"
    assert item["url"] == "https://www.youtube.com/watch?v=g6Die8gVFn0"
    assert item["title"] == "OLED iPad Mini is The Most Apple Product They've Ever Appled"
    assert item["published_at"] == datetime(2026, 11, 3, 14, 1, 31, tzinfo=UTC)
    payload = item["payload"]
    assert payload["author"] == "Marques Brownlee"
    assert payload["summary"].startswith("iPad Mini 8 Refresh gets a big refresh")
    assert payload["body"][0] == {"kind": "paragraph", "text": payload["summary"]}
    assert payload["image"] == {
        "url": "https://i4.ytimg.com/vi/g6Die8gVFn0/hqdefault.jpg",
        "width": 480,
        "height": 360,
        "alt": "Thumbnail of OLED iPad Mini is The Most Apple Product They've Ever Appled",
        "renditions": [
            {
                "url": "https://i4.ytimg.com/vi/g6Die8gVFn0/mqdefault.jpg",
                "w_px": 320,
                "h_px": 180,
            },
            {
                "url": "https://i4.ytimg.com/vi/g6Die8gVFn0/hqdefault.jpg",
                "w_px": 480,
                "h_px": 360,
                "content_box": [0.0, 0.125, 1.0, 0.875],
            },
            {
                "url": "https://i4.ytimg.com/vi/g6Die8gVFn0/sddefault.jpg",
                "w_px": 640,
                "h_px": 480,
                "content_box": [0.0, 0.125, 1.0, 0.875],
            },
            {
                "url": "https://i4.ytimg.com/vi/g6Die8gVFn0/maxresdefault.jpg",
                "w_px": 1280,
                "h_px": 720,
            },
        ],
    }
    video = payload["video"]
    assert video["source"] == "feed"
    assert video["id"] == "g6Die8gVFn0"
    assert video["channel_id"] == CHANNEL
    assert video["channel_url"] == f"https://www.youtube.com/channel/{CHANNEL}"
    assert video["updated_at"] == "2026-11-05T17:48:00+00:00"
    assert video["stats"] == {
        "views": 8897865,
        "likes": 108632,
        "comments": None,
        "as_of": NOW.isoformat(),
    }
    assert video["is_short"] is False
    # What only the API knows says "unknown" — except a length nobody read, which is **absent**
    # (TASK-DK0307): the row prints without it and no shape may gate on a `null`.
    assert "duration_s" not in video, "a length nobody read is absent, not null"
    assert video["captions"] is None and video["tags"] == []


async def test_shorts_are_marked(youtube) -> None:
    web = FakeYouTube()
    items = by_id(
        await youtube.fetch(web.ctx(), {"url": "https://www.youtube.com/channel/" + CHANNEL})
    )
    assert {k: v["payload"]["video"]["is_short"] for k, v in items.items()} == {
        "yt:video:g6Die8gVFn0": False,
        "yt:video:2reQut8WNGc": False,
        "yt:video:ai1gIWacf0I": True,
    }
    shorts = [r for r in web.requests if r.url.path.startswith("/shorts/")]
    assert {r.method for r in shorts} == {"HEAD"}
    assert len(shorts) == 3  # the redirect is read, never followed


async def test_a_shorts_check_that_says_nothing_is_unknown(youtube) -> None:
    class Down(FakeYouTube):
        def handler(self, request: httpx.Request) -> httpx.Response:
            if request.url.path.startswith("/shorts/"):
                self.requests.append(request)
                return httpx.Response(500)
            return super().handler(request)

    items = await youtube.fetch(Down().ctx(), {"url": "https://www.youtube.com/channel/" + CHANNEL})
    assert isinstance(items, list)
    assert {i["payload"]["video"]["is_short"] for i in items} == {None}


async def test_counts_never_make_a_new_version(youtube) -> None:
    """Views and likes change on every fetch; they are not content."""
    first = by_id(
        await youtube.fetch(
            FakeYouTube().ctx(), {"url": "https://www.youtube.com/channel/" + CHANNEL}
        )
    )
    bumped = FEED.replace(b'views="8897865"', b'views="9999999"')
    again = by_id(
        await youtube.fetch(
            FakeYouTube(feed=httpx.Response(200, content=bumped)).ctx(),
            {"url": "https://www.youtube.com/channel/" + CHANNEL},
        )
    )
    a, b = first["yt:video:g6Die8gVFn0"], again["yt:video:g6Die8gVFn0"]
    assert a["payload"]["video"]["stats"]["views"] != b["payload"]["video"]["stats"]["views"]
    assert content_hash({**a["payload"], "type": "video"}) == content_hash(
        {**b["payload"], "type": "video"}
    )


async def test_the_limit_caps_the_feed(youtube) -> None:
    items = await youtube.fetch(
        FakeYouTube().ctx(), {"url": "https://www.youtube.com/channel/" + CHANNEL, "limit": 2}
    )
    assert isinstance(items, list) and len(items) == 2


async def test_a_feed_404_is_retried_not_not_found(youtube) -> None:
    """YouTube's feed answers 404 to everyone for hours at a time (2026-11-09)."""
    web = FakeYouTube(feed=httpx.Response(404))
    result = await youtube.fetch(web.ctx(), {"url": "https://www.youtube.com/channel/" + CHANNEL})
    assert result == TypedFailure("unreachable", "youtube feed answered 404")


@pytest.mark.parametrize(
    ("url", "failure"),
    [
        ("https://www.youtube.com/@nobody", TypedFailure("not_found", "youtube handle not found")),
        (
            "https://www.youtube.com/watch?v=AAAAAAAAAAA",
            TypedFailure("parse_error", "youtube page names no channel; add an API key"),
        ),
    ],
)
async def test_a_link_that_names_no_channel_fails_typed(youtube, url, failure) -> None:
    assert await youtube.fetch(FakeYouTube().ctx(), {"url": url}) == failure


async def test_a_consent_page_is_named(youtube) -> None:
    class Consent(FakeYouTube):
        def handler(self, request: httpx.Request) -> httpx.Response:
            if request.url.host == "consent.youtube.com":
                return httpx.Response(200, content=b"<html>Before you continue</html>")
            if request.url.path == "/@mkbhd":
                return httpx.Response(
                    302, headers={"Location": "https://consent.youtube.com/m?continue=x"}
                )
            return super().handler(request)

    result = await youtube.fetch(Consent().ctx(), {"url": "https://www.youtube.com/@mkbhd"})
    assert result == TypedFailure(
        "parse_error", "youtube answered with a consent page; add an API key"
    )


# --- With a key: the Data API ---------------------------------------------------------


WITH_KEY = {"url": "https://www.youtube.com/@mkbhd", "api_key": KEY}


async def test_the_api_fills_in_everything(youtube) -> None:
    web = FakeYouTube()
    items = by_id(await youtube.fetch(web.ctx(), {**WITH_KEY, "limit": 3}))
    assert len(items) == 3
    item = items["yt:video:vid00000000"]
    payload = item["payload"]
    assert payload["body"] == [
        {"kind": "paragraph", "text": "First line."},
        {"kind": "paragraph", "text": "Second paragraph wraps."},
    ]
    assert payload["image"]["url"].endswith("maxresdefault.jpg")  # the largest size wins
    # The API states each size's own pixels in a response already paid for: the flow reads the
    # ladder, and a 4:3 form says where the 16:9 picture sits inside it (D148).
    assert payload["image"]["renditions"] == [
        {
            "url": "https://i.ytimg.com/vi/vid00000000/hqdefault.jpg",
            "w_px": 480,
            "h_px": 360,
            "content_box": [0.0, 0.125, 1.0, 0.875],
        },
        {
            "url": "https://i.ytimg.com/vi/vid00000000/maxresdefault.jpg",
            "w_px": 1280,
            "h_px": 720,
        },
    ]
    video = payload["video"]
    assert video["source"] == "api"
    assert video["duration_s"] == 847
    assert video["captions"] is True
    assert video["definition"] == "hd" and video["licensed"] is True
    assert video["tags"] == ["iPad", "review"]
    assert (video["category_id"], video["category"]) == ("28", "Science & Technology")
    assert video["topic_categories"] == ["https://en.wikipedia.org/wiki/Technology"]
    assert video["live"] == "none" and video["made_for_kids"] is False
    assert video["stats"] == {
        "views": 8897865,
        "likes": 108632,
        "comments": 9120,
        "as_of": NOW.isoformat(),
    }
    assert set(video["thumbnails"]) == {"high", "maxres"}
    assert video["channel"]["subscribers"] == 20000000
    assert video["channel"]["custom_url"] == "@mkbhd"


async def test_the_api_is_asked_once_per_kind(youtube) -> None:
    web = FakeYouTube()
    await youtube.fetch(web.ctx(), {**WITH_KEY, "limit": 50})
    api = [r for r in web.requests if r.url.host == "www.googleapis.com"]
    assert [r.url.path.rsplit("/", 1)[-1] for r in api] == [
        "channels",
        "playlistItems",
        "videos",  # all 50 ids in one call
        "videoCategories",
    ]
    assert dict(api[0].url.params)["forHandle"] == "@mkbhd"
    assert len(dict(api[2].url.params)["id"].split(",")) == 50
    # The feed and the page are not needed with a key.
    assert not [r for r in web.requests if r.url.path in ("/feeds/videos.xml", "/@mkbhd")]


async def test_the_key_goes_only_in_a_header(youtube) -> None:
    web = FakeYouTube()
    items = await youtube.fetch(web.ctx(), WITH_KEY)
    for request in web.requests:
        assert KEY not in str(request.url)
        if request.url.host == "www.googleapis.com":
            assert request.headers["X-Goog-Api-Key"] == KEY
        else:
            assert "X-Goog-Api-Key" not in request.headers  # never sent to YouTube's pages
    assert KEY not in json.dumps(items, default=str)


async def test_feed_and_api_items_are_the_same_items(youtube) -> None:
    """Adding a key later must not fork a channel's items."""
    feed_item = by_id(await youtube.fetch(FakeYouTube().ctx(), {"url": WITH_KEY["url"]}))[
        "yt:video:g6Die8gVFn0"
    ]
    api_web = FakeYouTube(
        playlistItems=httpx.Response(
            200, json={"items": [{"contentDetails": {"videoId": "g6Die8gVFn0"}}]}
        )
    )
    api_item = by_id(await youtube.fetch(api_web.ctx(), WITH_KEY))["yt:video:g6Die8gVFn0"]
    assert feed_item["external_id"] == api_item["external_id"]
    assert feed_item["url"] == api_item["url"]


def google_error(status: int, reason: str, message: str = "") -> httpx.Response:
    return httpx.Response(
        status,
        json={
            "error": {
                "code": status,
                "message": message,
                "errors": [{"reason": reason, "message": message}],
            }
        },
    )


@pytest.mark.parametrize(
    "answer",
    [
        google_error(400, "badRequest", "API key not valid. Please pass a valid API key."),
        google_error(400, "keyInvalid"),
        google_error(
            403, "accessNotConfigured", "YouTube Data API v3 has not been used in project 1"
        ),
    ],
)
async def test_a_refused_key_fails_visibly(youtube, answer) -> None:
    result = await youtube.fetch(FakeYouTube(channels=answer).ctx(), WITH_KEY)
    assert result == TypedFailure("auth_required", "youtube api key rejected")


@pytest.mark.parametrize(
    "answer",
    [google_error(403, "quotaExceeded"), httpx.Response(503), httpx.Response(429)],
)
async def test_a_spent_quota_or_outage_falls_back_to_the_feed(youtube, answer) -> None:
    web = FakeYouTube(videos=answer)
    items = by_id(await youtube.fetch(web.ctx(), WITH_KEY))
    assert sorted(items) == sorted(f"yt:video:{i}" for i in FEED_IDS)
    assert {i["payload"]["video"]["source"] for i in items.values()} == {"feed"}


async def test_a_private_playlist_is_not_found(youtube) -> None:
    web = FakeYouTube(playlistItems=google_error(403, "playlistItemsNotAccessible"))
    config = {
        "url": "https://www.youtube.com/playlist?list=PLBsP89CPrMeM2MmF4suOeT0vsic9nEC2Y",
        "api_key": KEY,
    }
    assert await youtube.fetch(web.ctx(), config) == TypedFailure(
        "not_found", "youtube says it is missing or private"
    )


async def test_a_video_link_finds_its_channel_through_the_api(youtube) -> None:
    web = FakeYouTube()
    await youtube.fetch(
        web.ctx(), {"url": "https://www.youtube.com/watch?v=g6Die8gVFn0", "api_key": KEY}
    )
    api = [r for r in web.requests if r.url.host == "www.googleapis.com"]
    assert [r.url.path.rsplit("/", 1)[-1] for r in api][:2] == ["videos", "channels"]
    assert dict(api[1].url.params)["id"] == CHANNEL


@pytest.mark.parametrize(
    ("value", "seconds"),
    [
        ("PT14M7S", 847),
        ("PT1H2M3S", 3723),
        ("P1DT1S", 86401),
        ("PT0S", 0),
        ("PT", None),
        ("soon", None),
        (None, None),
    ],
)
def test_iso_durations(youtube, value, seconds) -> None:
    assert youtube.parse_duration(value) == seconds


# --- Config ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("config", "detail"),
    [
        ({}, "config.url is not a YouTube channel, playlist or video"),
        (
            {"url": "https://youtube.com/@mkbhd"},
            "config.url is not a YouTube channel, playlist or video",
        ),
        (
            {"url": "https://www.youtube.com/channel/UCshort"},
            "config.url is not a YouTube channel, playlist or video",
        ),
        ({"url": "https://www.youtube.com/@mkbhd", "limit": 51}, "config.limit is out of range"),
        ({"url": "https://www.youtube.com/@mkbhd", "limit": True}, "config.limit is out of range"),
        (
            {"url": "https://www.youtube.com/@mkbhd", "api_key": "two words"},
            "config.api_key is not an API key",
        ),
    ],
)
async def test_a_wrong_config_fails_without_a_request(youtube, config, detail) -> None:
    web = FakeYouTube()
    assert await youtube.fetch(web.ctx(), config) == TypedFailure("schema_violation", detail)
    assert web.requests == []


def test_manifest_and_schema(youtube) -> None:
    loaded, _ = PluginHost(REPO_ROOT / "plugins").discover()
    plugin = next(p for p in loaded if p.manifest.id == "youtube")
    assert plugin.manifest.produces == ("video@1",)
    schema = json.loads((REPO_ROOT / "plugins/youtube/config.schema.json").read_text("utf-8"))
    assert schema["required"] == ["url"]
    assert schema["properties"]["url"]["readOnly"] is True
    assert schema["properties"]["api_key"]["secret"] is True
    assert schema["properties"]["limit"]["default"] == youtube.DEFAULT_LIMIT
    # The schema's pattern and the plugin's parser accept the same addresses.
    import re

    pattern = re.compile(schema["properties"]["url"]["pattern"])
    for url in [
        "https://www.youtube.com/channel/" + CHANNEL,
        "https://www.youtube.com/@mkbhd",
        "https://www.youtube.com/c/mkbhd",
        "https://www.youtube.com/user/marquesbrownlee",
        "https://www.youtube.com/playlist?list=PLBsP89CPrMeM2MmF4suOeT0vsic9nEC2Y",
        "https://www.youtube.com/watch?v=g6Die8gVFn0",
        "https://www.youtube.com/watch?v=short",
        "https://youtu.be/g6Die8gVFn0",
    ]:
        assert bool(pattern.match(url)) == (youtube.parse_link(url) is not None), url


# --- Duration without a key (TASK-DK0307) ---------------------------------------------

#: The recorded watch page with the one field the pass reads spliced in, as YouTube serves it.
LENGTH_PAGE = WATCH_PAGE.replace(
    b'"videoDetails":{"videoId"', b'"videoDetails":{"lengthSeconds":"465","videoId"'
)


def duration_ctx(youtube, *, watch: bytes | None = None, status: int = 200):
    """A context whose watch page answers `watch`, logging what the plugin says about it."""
    fake = FakeYouTube()
    logged: list[tuple] = []
    inner = fake.handler

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/watch":
            fake.requests.append(request)
            return httpx.Response(status, content=watch if watch is not None else LENGTH_PAGE)
        return inner(request)

    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport, follow_redirects=True)
    ctx = HostContext(
        http=client,
        now=lambda: NOW,
        log=lambda *args, **kwargs: logged.append(args),
    )
    return fake, ctx, logged


def watch_requests(fake: FakeYouTube) -> list[str]:
    return [p for p in fake.paths() if p.endswith("/watch")]


async def test_the_duration_pass_reads_only_the_newest_n(youtube) -> None:
    """Falsifier 1 and 3: the newest item states its length and where it came from; one request."""
    fake, ctx, _logged = duration_ctx(youtube)
    items = by_id(
        await youtube.fetch(
            ctx, {"url": f"https://www.youtube.com/channel/{CHANNEL}", "duration_limit": 1}
        )
    )
    first = items["yt:video:" + FEED_IDS[0]]["payload"]["video"]
    assert first["duration_s"] == 465, "the length the page states, in seconds"
    assert first["duration_source"] == "watch-page", "and where it came from"
    for other in FEED_IDS[1:]:
        assert "duration_s" not in items["yt:video:" + other]["payload"]["video"], other
    assert watch_requests(fake) == ["GET www.youtube.com/watch"], "one page for one video"


async def test_duration_off_asks_no_watch_page(youtube) -> None:
    """Falsifier 2: off is the default, and off means no request and no key at all."""
    fake, ctx, _logged = duration_ctx(youtube)
    items = await youtube.fetch(ctx, {"url": f"https://www.youtube.com/channel/{CHANNEL}"})
    assert watch_requests(fake) == [], "the pass is opt-in"
    for item in items:
        video = item["payload"]["video"]
        assert "duration_s" not in video, "absent, not null and not zero"
        assert "duration_source" not in video


async def test_a_page_that_states_no_length_leaves_the_key_out(youtube) -> None:
    """The recorded page carries no `lengthSeconds`: the ingest succeeds, the row says nothing."""
    fake, ctx, logged = duration_ctx(youtube, watch=WATCH_PAGE)
    items = await youtube.fetch(
        ctx, {"url": f"https://www.youtube.com/channel/{CHANNEL}", "duration_limit": 2}
    )
    assert isinstance(items, list) and len(items) == len(FEED_IDS), "the entries still print"
    for item in items:
        assert "duration_s" not in item["payload"]["video"]
    assert watch_requests(fake) == ["GET www.youtube.com/watch"] * 2, "the bound, not the feed"
    assert any("no-length-on-page" in str(row) for row in logged), logged


async def test_a_refused_watch_page_leaves_the_length_out(youtube) -> None:
    """A refusal is typed and non-fatal: the row prints, the reason is logged, nothing is raised."""
    _fake, ctx, logged = duration_ctx(youtube, status=429)
    items = await youtube.fetch(
        ctx, {"url": f"https://www.youtube.com/channel/{CHANNEL}", "duration_limit": 1}
    )
    assert isinstance(items, list) and items
    assert "duration_s" not in items[0]["payload"]["video"]
    assert any("http_429" in str(row) for row in logged), logged


async def test_lengths_past_the_duration_limit_are_stated_owed(youtube) -> None:
    """The duration cap never hides what it skipped: each unread row carries its debt."""
    _fake, ctx, _logged = duration_ctx(youtube)
    items = await youtube.fetch(
        ctx, {"url": f"https://www.youtube.com/channel/{CHANNEL}", "duration_limit": 1}
    )
    assert items[0]["payload"]["video"]["duration_s"] == 465
    owed = [
        item
        for item in items[1:]
        if item["payload"]["video"].get("duration_owed") == "duration_limit"
    ]
    assert len(owed) == len(FEED_IDS) - 1, "every row past the limit states the owed length"
    accounting = ctx.state.get("accounting")
    assert isinstance(accounting, dict)
    assert accounting.get("skipped_by_budget") == len(FEED_IDS) - 1
    assert accounting.get("duration_absent") == len(FEED_IDS) - 1


async def test_duration_off_states_no_debt(youtube) -> None:
    """Off is the reader's setting, not a budget that skipped work."""
    _fake, ctx, _logged = duration_ctx(youtube)
    items = await youtube.fetch(ctx, {"url": f"https://www.youtube.com/channel/{CHANNEL}"})
    assert all("duration_owed" not in item["payload"]["video"] for item in items)
    assert not ctx.state.get("accounting")
