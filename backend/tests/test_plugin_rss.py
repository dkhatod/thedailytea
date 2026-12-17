"""The first-party RSS plugin, loaded through the real plugin host. No network."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import httpx
import pytest

from app.plugins.host import PluginHost
from app.plugins.sdk import TypedFailure
from app.services.ingest import HostContext

REPO_ROOT = Path(__file__).resolve().parents[2]

SUBSTACK_RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:dc="http://purl.org/dc/elements/1.1/"
     xmlns:content="http://purl.org/rss/1.0/modules/content/" version="2.0">
  <channel>
    <title>Example Substack</title>
    <link>https://example.substack.com</link>
    <item>
      <title><![CDATA[Second post]]></title>
      <description><![CDATA[<p>A <b>short</b> summary&nbsp;with
&#8217;entities&#8217;.</p>]]></description>
      <link>https://example.substack.com/p/second-post</link>
      <guid isPermaLink="false">https://example.substack.com/p/second-post</guid>
      <dc:creator><![CDATA[Ada Writer]]></dc:creator>
      <pubDate>Sat, 10 Oct 2026 12:00:00 GMT</pubDate>
      <content:encoded><![CDATA[
        <p>The full post body.</p><h2>More</h2>
        <p><img src="https://img.test/1.png" alt="a pic"> and more &amp; more.</p>
      ]]></content:encoded>
    </item>
    <item>
      <title><![CDATA[First post]]></title>
      <link>https://example.substack.com/p/first-post</link>
      <guid isPermaLink="false">post-1</guid>
      <pubDate>not a date</pubDate>
      <content:encoded><![CDATA[<p>Simple body.</p>]]></content:encoded>
    </item>
    <item>
      <title><![CDATA[Excerpt only]]></title>
      <description><![CDATA[<p>Just a teaser.</p>]]></description>
      <link>https://example.substack.com/p/excerpt</link>
      <guid isPermaLink="false">https://example.substack.com/p/excerpt</guid>
    </item>
    <item>
      <title><![CDATA[No identity at all]]></title>
    </item>
  </channel>
</rss>"""


SUMMARY_RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:content="http://purl.org/rss/1.0/modules/content/" version="2.0">
  <channel>
    <title>Summary feed</title>
    <item>
      <title>Post</title>
      <description><![CDATA[The publisher's card copy says something else entirely.]]></description>
      <link>https://summary.test/p/1</link>
      <guid>summary-1</guid>
      <content:encoded><![CDATA[
        <p>The story opens on a quiet wetland morning.</p>
        <p>More body copy.</p>
      ]]></content:encoded>
    </item>
  </channel>
</rss>"""

ATOM = b"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Atom example</title>
  <entry>
    <id>urn:uuid:1</id>
    <title>An atom entry</title>
    <link rel="alternate" href="https://atom.test/entry-1"/>
    <published>2026-10-09T08:30:00Z</published>
    <summary><![CDATA[<i>Summary with &#8217;entities&#8217;</i>]]></summary>
    <content><![CDATA[<p>Full atom body.</p>]]></content>
    <author><name>Grace</name></author>
  </entry>
  <entry>
    <id>urn:uuid:2</id>
    <title>Summary only</title>
    <link rel="alternate" href="https://atom.test/entry-2"/>
    <published>2026-10-08T08:30:00Z</published>
    <summary>No full content.</summary>
  </entry>
  <entry>
    <id>urn:uuid:3</id>
    <title>Xhtml entry</title>
    <link rel="alternate" href="https://atom.test/entry-3"/>
    <published>2026-10-07T08:30:00Z</published>
    <content type="xhtml"><div xmlns="http://www.w3.org/1999/xhtml">
      <p>Xhtml body.</p>
    </div></content>
  </entry>
  <entry>
    <id>urn:uuid:4</id>
    <title>Code only</title>
    <link rel="alternate" href="https://atom.test/entry-4"/>
    <published>2026-10-06T08:30:00Z</published>
    <summary>A description teaser.</summary>
    <content><![CDATA[<pre>def x():
    return 1</pre>]]></content>
  </entry>
</feed>"""


@pytest.fixture(scope="module")
def rss():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "rss").module


def _ctx(handler) -> HostContext:
    return HostContext(http=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def test_manifest_declares_a_config_schema() -> None:
    loaded, _ = PluginHost(REPO_ROOT / "plugins").discover()
    manifest = next(p for p in loaded if p.manifest.id == "rss").manifest
    schema = manifest.config_schema
    assert schema is not None
    assert schema["required"] == ["url"]
    properties = schema["properties"]
    assert isinstance(properties, dict)
    # The feed URL is the source's identity: shown, never edited (docs/adr/0014).
    assert properties["url"]["readOnly"] is True
    assert {"full_text", "include_images"} <= properties.keys()


def test_substack_rss_maps_to_article_items(rss) -> None:
    items = rss.parse_feed(SUBSTACK_RSS)
    assert isinstance(items, list)
    assert [i["external_id"] for i in items] == [
        "https://example.substack.com/p/second-post",
        "post-1",
    ]
    first = items[0]
    assert first["type"] == "article"
    assert first["schema_version"] == 1
    assert first["title"] == "Second post"
    assert first["url"] == "https://example.substack.com/p/second-post"
    assert first["published_at"] == dt.datetime(2026, 10, 10, 12, tzinfo=dt.UTC)
    # The card summary comes from the cleaned post body, not from the
    # publisher's description (the description is their card copy, not ours).
    assert first["payload"]["summary"] == "The full post body."
    assert "short summary" not in first["payload"]["summary"]
    assert first["payload"]["body"] == [
        {"kind": "paragraph", "text": "The full post body."},
        {"kind": "heading", "level": 2, "text": "More"},
        {
            "kind": "image",
            "url": "https://img.test/1.png",
            "alt": "a pic",
        },
        {"kind": "paragraph", "text": "and more & more."},
    ]
    assert first["payload"]["image"] == {
        "url": "https://img.test/1.png",
        "alt": "a pic",
    }
    assert items[1]["payload"]["body"] == [{"kind": "paragraph", "text": "Simple body."}]
    assert "image" not in items[1]["payload"]
    assert first["payload"]["author"] == "Ada Writer"
    # An unparseable date is no date, not a crash.
    assert items[1]["published_at"] is None


def test_summary_comes_from_the_cleaned_body_not_the_description(rss) -> None:
    # The feed's description is the publisher's card copy; the item card shows
    # the article the reader actually got.
    items = rss.parse_feed(SUMMARY_RSS)
    assert [item["payload"]["summary"] for item in items] == [
        "The story opens on a quiet wetland morning."
    ]


def test_atom_maps_to_article_items(rss) -> None:
    items = rss.parse_feed(ATOM)
    assert isinstance(items, list)
    first, xhtml, code_only = items
    assert first["external_id"] == "urn:uuid:1"
    assert first["url"] == "https://atom.test/entry-1"
    assert first["published_at"] == dt.datetime(2026, 10, 9, 8, 30, tzinfo=dt.UTC)
    assert first["payload"]["author"] == "Grace"
    # The card summary comes from the cleaned body, not the publisher's
    # summary element.
    assert first["payload"]["summary"] == "Full atom body."
    assert first["payload"]["body"] == [{"kind": "paragraph", "text": "Full atom body."}]
    # xhtml content flattens to text, then takes the same block walk.
    assert xhtml["external_id"] == "urn:uuid:3"
    assert xhtml["payload"]["body"] == [{"kind": "paragraph", "text": "Xhtml body."}]
    assert xhtml["payload"]["summary"] == "Xhtml body."
    # A body with no readable text falls back to the description.
    assert code_only["external_id"] == "urn:uuid:4"
    assert code_only["payload"]["body"] == [{"kind": "code", "text": "def x():\n    return 1"}]
    assert code_only["payload"]["summary"] == "A description teaser."


def test_full_text_false_emits_summary_only_items(rss) -> None:
    """ADR-0010 §2's "no body -> drop" rule is conditional on `full_text`
    (docs/adr/0013): a source explicitly set to summary-only keeps every
    item that has identity, including the one that used to be dropped for
    having no `content:encoded` at all."""
    items = rss.parse_feed(SUBSTACK_RSS, full_text=False)
    assert isinstance(items, list)
    assert [i["external_id"] for i in items] == [
        "https://example.substack.com/p/second-post",
        "post-1",
        "https://example.substack.com/p/excerpt",
    ]
    for item in items:
        assert "body" not in item["payload"]  # omitted, not [] -- see _item()
        assert "image" not in item["payload"]
    # The description, entities decoded, is the summary when there is no body.
    assert items[0]["payload"]["summary"] == "A short summary with \u2019entities\u2019."
    assert items[2]["payload"]["summary"] == "Just a teaser."


def test_include_images_false_strips_the_lead_image_and_body_images(rss) -> None:
    items = rss.parse_feed(SUBSTACK_RSS, include_images=False)
    first = items[0]
    assert "image" not in first["payload"]
    assert all(block["kind"] != "image" for block in first["payload"]["body"])
    # Full text is still there -- only images are affected.
    assert first["payload"]["body"][0] == {"kind": "paragraph", "text": "The full post body."}


@pytest.mark.parametrize(
    "document",
    [
        b"<rss><channel><item>",
        b"<html><body>not a feed</body></html>",
        b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY a "aaaa">]><rss>&a;</rss>',
    ],
)
def test_bad_documents_are_a_parse_error(rss, document: bytes) -> None:
    result = rss.parse_feed(document)
    assert isinstance(result, TypedFailure)
    assert result.kind == "parse_error"


async def test_fetch_reads_the_configured_url(rss) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, content=SUBSTACK_RSS)

    items = await rss.fetch(
        _ctx(handler), {"url": "https://example.substack.com/feed", "fetch_full_story": False}
    )
    assert seen == ["https://example.substack.com/feed"]
    assert isinstance(items, list) and len(items) == 2


async def test_the_feed_fetches_a_story_its_entry_only_summarised(rss) -> None:
    """ADR-0091: on by default, robots.txt first, and the body becomes the story."""
    story = (
        "<html><body><article><h1>Second post</h1>"
        + "".join(f"<p>Paragraph {n} of the story, with its own words in it.</p>" for n in range(8))
        + "</article></body></html>"
    ).encode()
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        seen.append(url)
        if url.endswith("/robots.txt"):
            return httpx.Response(404)
        if url == "https://example.substack.com/p/second-post":
            return httpx.Response(200, content=story)
        return httpx.Response(200, content=SUBSTACK_RSS)

    items = await rss.fetch(_ctx(handler), {"url": "https://example.substack.com/feed"})
    assert isinstance(items, list)
    story_item = next(i for i in items if i["title"] == "Second post")
    assert story_item["payload"]["story"]["state"] == "fetched"
    assert story_item["payload"]["story"]["words"] > 40
    assert "Paragraph 0 of the story" in " ".join(
        str(block.get("text") or "") for block in story_item["payload"]["body"]
    )
    assert seen[0] == "https://example.substack.com/feed"
    assert "https://example.substack.com/robots.txt" in seen


async def test_fetch_threads_extraction_settings_from_config(rss) -> None:
    items = await rss.fetch(
        _ctx(lambda r: httpx.Response(200, content=SUBSTACK_RSS)),
        {"url": "https://example.substack.com/feed", "full_text": False},
    )
    assert isinstance(items, list)
    assert len(items) == 3  # the excerpt-only item is no longer dropped
    assert all("body" not in i["payload"] for i in items)


@pytest.mark.parametrize(
    ("status", "kind"),
    [
        (401, "auth_required"),
        (403, "auth_required"),
        (429, "rate_limited"),
        (404, "not_found"),
        # A host that answered and refused, not a host we could not reach: 400
        # is Substack refusing `offset`, 405 a blocked verb, 418 anything else
        # unusual (docs/adr/0061).
        (400, "refused"),
        (405, "refused"),
        (418, "refused"),
        # 5xx is the host failing, so the same request can work next time.
        (500, "unreachable"),
        (503, "unreachable"),
    ],
)
async def test_http_errors_are_typed(rss, status: int, kind: str) -> None:
    result = await rss.fetch(_ctx(lambda r: httpx.Response(status)), {"url": "https://x.test/"})
    assert isinstance(result, TypedFailure)
    assert result.kind == kind


async def test_missing_url_is_a_schema_violation(rss) -> None:
    result = await rss.fetch(_ctx(lambda r: httpx.Response(200)), {})
    assert isinstance(result, TypedFailure)
    assert result.kind == "schema_violation"


def _heavy_feed(items: int = 40, paragraphs: int = 40) -> bytes:
    """A feed large enough that parsing it takes a measurable slice of CPU (a busy publication)."""
    para = "<p>" + "word " * 60 + "<b>bold</b> &amp; more.</p>"
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss xmlns:content="http://purl.org/rss/1.0/modules/content/" version="2.0"><channel>',
        "<title>Heavy</title><link>https://heavy.test</link>",
    ]
    for i in range(items):
        parts.append(
            f"<item><title>Post {i}</title><link>https://heavy.test/p/{i}</link>"
            f"<guid>heavy-{i}</guid><pubDate>Sat, 10 Oct 2026 12:00:00 GMT</pubDate>"
            f"<content:encoded><![CDATA[{'<div>' + para * paragraphs + '</div>'}]]>"
            f"</content:encoded></item>"
        )
    parts.append("</channel></rss>")
    return "".join(parts).encode()


@pytest.mark.asyncio()
async def test_parsing_a_feed_does_not_stall_the_event_loop(rss) -> None:
    """A busy publication's feed is parsed off the event loop, so other sources keep moving.

    Measured on the 16-source dev pool: six substack feeds' `parse_feed` cost 50-290 ms of CPU
    each on the worker's one loop, and every other source's database write waited behind it
    (event-loop stalls of 1.0-1.6 s a run; 12.2-13.0 s of a 12.4-12.7 s warm grab).
    """
    import asyncio
    import time

    body = _heavy_feed()

    async def handler(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(0.02)  # a real fetch waits on the network; the loop must keep serving
        return httpx.Response(200, content=body)

    ctx = _ctx(handler)
    # The parse this test guards is a real slice of CPU: below ~100 ms a blocking parse would
    # hide inside the ticker's own granularity and the test would pass for the wrong reason.
    started = time.perf_counter()
    parsed = rss.parse_feed(body)
    parse_ms = (time.perf_counter() - started) * 1000.0
    assert isinstance(parsed, list) and len(parsed) == 40
    assert parse_ms > 100.0, f"fixture too light to detect a stall: {parse_ms:.0f} ms"

    gaps: list[float] = []
    stop = asyncio.Event()

    async def ticker() -> None:
        last = time.perf_counter()
        while True:
            await asyncio.sleep(0.005)
            now = time.perf_counter()
            gaps.append((now - last) * 1000.0)
            last = now
            if stop.is_set():
                break

    task = asyncio.create_task(ticker())
    try:
        items = await rss.fetch(ctx, {"url": "https://heavy.test/feed"})
    finally:
        stop.set()
        await task
    assert isinstance(items, list) and len(items) == 40
    assert gaps, "the ticker never ran: the loop was blocked from the start"
    assert max(gaps) < 60.0, (
        f"the loop stalled {max(gaps):.0f} ms while a feed parsed ({parse_ms:.0f} ms of parse)"
    )
