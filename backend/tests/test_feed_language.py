"""Feed language reaches payload.language and the facts contract.

The source states it, the plugin stores it, and facts never assume English when
the source states nothing.
"""

from __future__ import annotations

import httpx

from app.curated.facts import StoredVersion, build_facts
from app.plugins.host import PluginHost
from app.services.ingest import HostContext
from tests.feeds import REPO_ROOT
from thedailytea_sdk.feedparse import parse_feed

RSS_WITH_LANGUAGE = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <title>Example</title>
  <language>  en-US  </language>
  <item>
    <title>One story</title>
    <link>https://example.test/one</link>
    <guid>one</guid>
    <description>A short summary of the story.</description>
  </item>
</channel></rss>"""

RSS_WITHOUT_LANGUAGE = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <title>Example</title>
  <item>
    <title>One story</title>
    <link>https://example.test/one</link>
    <guid>one</guid>
    <description>A short summary of the story.</description>
  </item>
</channel></rss>"""

ATOM_WITH_LANGUAGES = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="fr">
  <title>Example</title>
  <entry>
    <id>urn:uuid:1</id>
    <title>One story</title>
    <link href="https://example.test/one"/>
    <updated>2026-11-22T10:00:00Z</updated>
    <summary>A short summary of the story.</summary>
  </entry>
  <entry xml:lang="de">
    <id>urn:uuid:2</id>
    <title>Two story</title>
    <link href="https://example.test/two"/>
    <updated>2026-11-22T11:00:00Z</updated>
    <summary>Another short summary.</summary>
  </entry>
</feed>"""

ATOM_WITHOUT_LANGUAGE = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Example</title>
  <entry>
    <id>urn:uuid:1</id>
    <title>One story</title>
    <link href="https://example.test/one"/>
    <updated>2026-11-22T10:00:00Z</updated>
    <summary>A short summary of the story.</summary>
  </entry>
</feed>"""

GOOGLE_NEWS = REPO_ROOT / "backend" / "tests" / "fixtures" / "google_news" / "top_stories.xml"


def _rss(language: str) -> bytes:
    return (
        "<rss version='2.0'><channel><title>Example</title>"
        f"<language>{language}</language>"
        "<item><title>One story</title><link>https://example.test/one</link>"
        "<guid>one</guid><description>A short summary of the story.</description></item>"
        "</channel></rss>"
    ).encode()


def _version(payload: dict[str, object]) -> StoredVersion:
    return StoredVersion(
        item_id="i1",
        version_id="v1",
        source_id="s1",
        plugin_id="rss",
        type="article",
        payload=payload,
        title="One story",
        url="https://example.test/one",
        outlet="BBC News",
    )


def test_rss_channel_language_reaches_payload_and_facts() -> None:
    items = parse_feed(RSS_WITH_LANGUAGE, full_text=False)
    assert isinstance(items, list) and len(items) == 1
    payload = items[0]["payload"]
    assert payload["language"] == "en-US"
    assert build_facts(_version(payload)).language == "en-US"


def test_atom_entry_language_overrides_the_feed_language() -> None:
    items = parse_feed(ATOM_WITH_LANGUAGES, full_text=False)
    assert isinstance(items, list) and len(items) == 2
    assert [item["payload"]["language"] for item in items] == ["fr", "de"]


def test_a_feed_without_language_writes_no_key_and_never_assumes_english() -> None:
    for document in (RSS_WITHOUT_LANGUAGE, ATOM_WITHOUT_LANGUAGE):
        items = parse_feed(document, full_text=False)
        assert isinstance(items, list) and len(items) == 1
        payload = items[0]["payload"]
        assert "language" not in payload
        assert build_facts(_version(payload)).language is None


def test_a_language_is_trimmed_capped_and_limited_to_rfc5646_characters() -> None:
    valid = parse_feed(_rss("  en-US  "), full_text=False)
    assert isinstance(valid, list) and valid[0]["payload"]["language"] == "en-US"
    capped = parse_feed(_rss("a" * 40), full_text=False)
    assert isinstance(capped, list) and capped[0]["payload"]["language"] == "a" * 35
    for raw in ("   ", "en US", "en_US", "en-US!"):
        items = parse_feed(_rss(raw), full_text=False)
        assert isinstance(items, list) and "language" not in items[0]["payload"]


async def test_google_news_channel_language_reaches_its_items() -> None:
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    module = next(p for p in loaded if p.manifest.id == "google_news").module
    document = GOOGLE_NEWS.read_bytes()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=document)

    ctx = HostContext(http=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    items = await module.fetch(ctx, {"feed": "topic:WORLD"})
    assert isinstance(items, list) and items
    assert all(item["payload"]["language"] == "en-US" for item in items)
