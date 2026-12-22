"""YouTube fan-out: the channel id is remembered in state and Shorts checks fan out wider.

No network: a recorded handle page and a generated Atom feed.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from pathlib import Path

import httpx2 as httpx
import pytest

from app.plugins.host import PluginHost
from app.services.ingest import HostContext
from tests.feeds import REPO_ROOT

FIXTURES = Path(__file__).parent / "fixtures" / "youtube"
HANDLE_PAGE = (FIXTURES / "handle_page.html").read_bytes()
CHANNEL = "UCBJycsmduvYEL83R_U4JriQ"
NOW = datetime(2026, 11, 9, 12, 0, tzinfo=UTC)


def feed(n: int) -> bytes:
    entries = []
    for i in range(n):
        vid = f"vid{i:08d}"
        entries.append(
            "<entry>"
            f"<id>yt:video:{vid}</id><yt:videoId>{vid}</yt:videoId>"
            f"<yt:channelId>{CHANNEL}</yt:channelId><title>Title {i}</title>"
            f'<link rel="alternate" href="https://www.youtube.com/watch?v={vid}"/>'
            f"<published>2026-11-0{(i % 8) + 1}T10:00:00+00:00</published>"
            "</entry>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015"'
        ' xmlns:media="http://search.yahoo.com/mrss/" xmlns="http://www.w3.org/2005/Atom">'
        f'<link rel="self" href="http://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL}"/>'
        f"<id>yt:channel:{CHANNEL}</id><yt:channelId>{CHANNEL}</yt:channelId>"
        "<title>Channel</title>" + "".join(entries) + "</feed>"
    ).encode()


class Web:
    def __init__(self, *, videos: int = 15, head_delay: float = 0.0) -> None:
        self.videos = videos
        self.head_delay = head_delay
        self.page_gets = 0
        self.feed_gets = 0
        self.short_heads = 0
        self.in_flight = 0
        self.peak = 0

    async def handler(self, request: httpx.Request) -> httpx.Response:
        url = request.url
        if url.path == "/@mkbhd":
            self.page_gets += 1
            return httpx.Response(200, content=HANDLE_PAGE)
        if url.path == "/feeds/videos.xml":
            self.feed_gets += 1
            return httpx.Response(200, content=feed(self.videos))
        if url.path.startswith("/shorts/"):
            self.short_heads += 1
            self.in_flight += 1
            self.peak = max(self.peak, self.in_flight)
            try:
                if self.head_delay:
                    await asyncio.sleep(self.head_delay)
                return httpx.Response(200)
            finally:
                self.in_flight -= 1
        return httpx.Response(404)

    def ctx(self) -> HostContext:
        client = httpx.AsyncClient(transport=httpx.MockTransport(self.handler))
        return HostContext(http=client, now=lambda: NOW)


@pytest.fixture(scope="module")
def youtube():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "youtube").module


async def test_a_handle_channel_id_is_remembered_in_state_between_fetches(youtube) -> None:
    """The 1.49 MB handle page is read once; the second run uses ctx.state."""
    web = Web()
    ctx = web.ctx()
    await youtube.fetch(ctx, {"url": "https://www.youtube.com/@mkbhd"})
    await youtube.fetch(ctx, {"url": "https://www.youtube.com/@mkbhd"})
    assert web.feed_gets == 2
    assert web.page_gets == 1, "the channel id was looked up from the page again"
    assert CHANNEL in str(ctx.state), "the channel id is not kept in ctx.state"


async def test_shorts_checks_fan_out_to_fifteen_in_one_wave(youtube) -> None:
    """Every video gets its Shorts check in one wave: all 15 in flight at once, not two rounds."""
    web = Web(videos=15, head_delay=0.05)
    items = await youtube.fetch(web.ctx(), {"url": "https://www.youtube.com/channel/" + CHANNEL})
    assert isinstance(items, list) and len(items) == 15
    assert web.short_heads == 15, "every video was checked"
    assert web.peak == 15, f"the 15 Shorts checks ran {web.peak} at a time, not one wave"
    assert youtube.SHORTS_CONCURRENCY >= 15, f"shorts concurrency is {youtube.SHORTS_CONCURRENCY}"
    assert {item["payload"]["video"]["is_short"] for item in items} == {True}


async def test_a_stale_cached_channel_id_is_refreshed_when_its_feed_answers_404(youtube) -> None:
    """A stale cached id (feed 404) pops the cache and re-reads the page once for the new id."""
    stale = "UCstale0000000000000000"

    class StaleFeedWeb:
        def __init__(self) -> None:
            self.page_gets = 0
            self.feed_ids: list[str] = []

        async def handler(self, request: httpx.Request) -> httpx.Response:
            url = request.url
            if url.path == "/@mkbhd":
                self.page_gets += 1
                return httpx.Response(200, content=HANDLE_PAGE)
            if url.path == "/feeds/videos.xml":
                channel = url.params.get("channel_id", "")
                self.feed_ids.append(str(channel))
                if channel != CHANNEL:
                    return httpx.Response(404)
                return httpx.Response(200, content=feed(15))
            if url.path.startswith("/shorts/"):
                return httpx.Response(200)
            return httpx.Response(404)

        def ctx(self) -> HostContext:
            client = httpx.AsyncClient(transport=httpx.MockTransport(self.handler))
            return HostContext(http=client, now=lambda: NOW)

    web = StaleFeedWeb()
    ctx = web.ctx()
    ctx.state["channels"] = {"handle:mkbhd": {"id": stale, "at": NOW.isoformat()}}
    items = await youtube.fetch(ctx, {"url": "https://www.youtube.com/@mkbhd"})
    assert isinstance(items, list) and len(items) == 15
    assert web.feed_ids == [stale, CHANNEL], "the feed was not retried with the refreshed id"
    assert web.page_gets == 1, "the page was not re-read after the cached id's feed answered 404"
    assert ctx.state["channels"]["handle:mkbhd"]["id"] == CHANNEL
