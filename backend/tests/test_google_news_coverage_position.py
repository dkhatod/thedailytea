"""Google News keeps the source's 1-based feed position after its date sort."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx

from app.curated.facts import StoredVersion, build_facts
from app.plugins.host import PluginHost
from app.services.ingest import HostContext
from tests.feeds import REPO_ROOT

NEWS_FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <title>Test News</title>
  <item>
    <title>Oldest story - Wire One</title>
    <link>https://news.google.com/rss/articles/one</link>
    <guid>one</guid>
    <pubDate>Sun, 29 Nov 2026 10:00:00 GMT</pubDate>
    <source url="https://one.test">Wire One</source>
  </item>
  <item>
    <title>Newest story - Wire Two</title>
    <link>https://news.google.com/rss/articles/two</link>
    <guid>two</guid>
    <pubDate>Sun, 29 Nov 2026 22:00:00 GMT</pubDate>
    <source url="https://two.test">Wire Two</source>
  </item>
  <item>
    <title>Middle story - Wire Three</title>
    <link>https://news.google.com/rss/articles/three</link>
    <guid>three</guid>
    <pubDate>Sun, 29 Nov 2026 16:00:00 GMT</pubDate>
    <source url="https://three.test">Wire Three</source>
  </item>
</channel></rss>"""


def _ctx() -> HostContext:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=NEWS_FEED)

    return HostContext(http=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


async def _module():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "google_news").module


async def test_positions_are_feed_order_after_the_date_sort() -> None:
    module = await _module()
    items = await module.fetch(_ctx(), {"feed": "search:test"})
    assert isinstance(items, list)
    assert [item["title"] for item in items] == [
        "Newest story",
        "Middle story",
        "Oldest story",
    ]
    assert {item["title"]: item["payload"]["coverage"]["position"] for item in items} == {
        "Newest story": 2,
        "Middle story": 3,
        "Oldest story": 1,
    }
    assert {item["title"]: item["payload"]["coverage"]["outlets"] for item in items} == {
        "Newest story": ["Wire Two"],
        "Middle story": ["Wire Three"],
        "Oldest story": ["Wire One"],
    }


async def test_a_limited_feed_keeps_the_original_positions() -> None:
    module = await _module()
    items = await module.fetch(_ctx(), {"feed": "search:test", "limit": 2})
    assert isinstance(items, list) and [item["title"] for item in items] == [
        "Newest story",
        "Middle story",
    ]
    assert [item["payload"]["coverage"]["position"] for item in items] == [2, 3]


async def test_facts_read_the_stated_position() -> None:
    module = await _module()
    items = await module.fetch(_ctx(), {"feed": "search:test"})
    assert isinstance(items, list)
    newest = items[0]
    published = newest["published_at"]
    assert isinstance(published, datetime) and published.tzinfo is UTC
    facts = build_facts(
        StoredVersion(
            item_id="i1",
            version_id="v1",
            source_id="s1",
            plugin_id="google_news",
            type="article",
            payload=newest["payload"],
            title=newest["title"],
            url=newest["url"],
            published_at=published,
            outlet="Google News",
        )
    )
    assert facts.coverage is not None
    assert facts.coverage.position == 2
    assert facts.coverage.outlets == ("Wire Two",)
