"""A plugin reports the publisher's own name as `payload.source_name` (ADR-0095 §2).

The host lifts the first non-empty `source_name` of a run onto the source row
(`services/ingest.py`), and every surface prints it through the resolver. The key
is additive SDK 1.6.0, so a plugin that states no name writes no key.

Synthetic documents only: each fixture is the smallest feed that proves one
rule, so a parser regression is named by the test that fails.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import httpx2 as httpx
import pytest

from app.plugins.feedparse import parse_feed
from app.plugins.host import PluginHost
from app.plugins.sdk import Item, TypedFailure
from app.services.ingest import HostContext

REPO_ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 11, 23, 9, 0, tzinfo=UTC)

RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <title>The Example</title>
  <item>
    <title>One story</title>
    <link>https://example.com/one</link>
    <guid>one</guid>
    <description>A short summary of the story.</description>
  </item>
  <item>
    <title>Another story</title>
    <link>https://example.com/two</link>
    <guid>two</guid>
    <description>Another short summary.</description>
  </item>
</channel></rss>"""

ATOM = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Atom Example</title>
  <entry>
    <title>One story</title>
    <id>tag:example.com,2026:one</id>
    <link href="https://example.com/one"/>
    <updated>2026-11-22T10:00:00Z</updated>
    <summary>A short summary of the story.</summary>
  </entry>
</feed>"""

NO_TITLE = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <title>One story</title>
    <id>tag:example.com,2026:one</id>
    <link href="https://example.com/one"/>
    <updated>2026-11-22T10:00:00Z</updated>
    <summary>A short summary of the story.</summary>
  </entry>
</feed>"""

YOUTUBE_FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:yt="http://www.youtube.com/xml/schemas/2015"
      xmlns:media="http://search.yahoo.com/mrss/">
  <title>Example Channel</title>
  <entry>
    <id>yt:video:abcdefghijk</id>
    <yt:videoId>abcdefghijk</yt:videoId>
    <yt:channelId>UCexampleexampleexamplex</yt:channelId>
    <title>A synthetic video</title>
    <published>2026-11-22T10:00:00Z</published>
    <author>
      <name>Example Channel</name>
      <uri>https://www.youtube.com/channel/UCexampleexampleexamplex</uri>
    </author>
    <media:group>
      <media:description>One paragraph of description.</media:description>
    </media:group>
  </entry>
</feed>"""


def _rss_and_atom(document: bytes) -> list[Item]:
    result = parse_feed(document, stories=True)
    assert isinstance(result, list), result
    return result


def test_an_rss_channel_title_reaches_every_item() -> None:
    for item in _rss_and_atom(RSS):
        assert item["payload"]["source_name"] == "The Example"


def test_an_atom_feed_title_reaches_every_item() -> None:
    for item in _rss_and_atom(ATOM):
        assert item["payload"]["source_name"] == "Atom Example"


def test_a_feed_with_no_title_writes_no_key() -> None:
    for item in _rss_and_atom(NO_TITLE):
        assert "source_name" not in item["payload"]


@pytest.fixture(scope="module")
def youtube():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "youtube").module


@pytest.fixture()
def youtube_ctx() -> HostContext:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/feeds/videos.xml":
            return httpx.Response(200, content=YOUTUBE_FEED)
        # The Shorts check: a 303 sends the video to its watch page, not a Short.
        return httpx.Response(303, headers={"Location": "https://www.youtube.com/watch?v=x"})

    return HostContext(
        http=httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False),
        now=lambda: NOW,
    )


async def test_a_youtube_entry_reports_its_channel_title(youtube, youtube_ctx) -> None:
    result = await youtube.fetch(
        youtube_ctx, {"url": "https://www.youtube.com/channel/UCexampleexampleexamplex"}
    )
    assert isinstance(result, list), result
    assert [item["payload"]["source_name"] for item in result] == ["Example Channel"]


async def test_a_youtube_video_with_no_channel_title_writes_no_key(youtube) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/feeds/videos.xml":
            return httpx.Response(200, content=YOUTUBE_FEED.replace(b"Example Channel", b""))
        return httpx.Response(303, headers={"Location": "https://www.youtube.com/watch?v=x"})

    ctx = HostContext(
        http=httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False),
        now=lambda: NOW,
    )
    result = await youtube.fetch(
        ctx, {"url": "https://www.youtube.com/channel/UCexampleexampleexamplex"}
    )
    assert not isinstance(result, TypedFailure), result
    for item in result:
        assert "source_name" not in item["payload"]
