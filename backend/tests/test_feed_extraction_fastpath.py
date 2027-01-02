"""The extraction fast path returns the same blocks without the unused fingerprint.

Trafilatura calculates a simhash fingerprint for every non-text output format, but
`article_blocks` reads only the extractor's HTML: its words and the pictures it kept. The
fast path calls the public `bare_extraction` and serializes the same HTML through the
pinned serializer, so blocks stay byte-identical while the fingerprint is not calculated.
The seam parity test fails on a dependency upgrade that changes either function; `GOLDEN`
pins the pre-change block outputs of the fixtures.
"""

from __future__ import annotations

import hashlib
import importlib
import json
from pathlib import Path
from typing import Any

import pytest
import trafilatura

from thedailytea_sdk import feedparse
from thedailytea_sdk.blocks import html_to_blocks

FIXTURES = Path(__file__).resolve().parent / "fixtures"
STORIES = {
    name: (FIXTURES / "stories" / f"{name}.html").read_text()
    for name in ("ars-story", "bbc-story", "paywalled-story")
}
RICH = (
    "<html><body><nav>" + "<a href='/x'>navigation</a>" * 20 + "</nav>"
    "<article><h1>Headline</h1>"
    + "<p>The harbour council budget meeting ran long enough to read as article copy today. "
    "It quoted <b>one official</b> and linked <a href='https://example.test/doc'>the docket</a>, "
    "then closed with &amp; an entity, a table and a figure.</p>"
    * 4
    + "<figure><img src='https://cdn.test/a/photo.jpg?crop=1' alt='marsh'>"
    "<figcaption>Marsh at dusk | Staff</figcaption></figure>"
    + "<table><tr><th>Col A</th><th>Col B</th></tr><tr><td>one</td><td>two</td></tr></table>"
    + "<ul><li>item one</li><li>item two</li></ul>"
    + "<blockquote>Quoted words in the piece.</blockquote>"
    + "<h2>Later</h2>"
    + "<p>Café naïve resumé text for decomposed unicode parity.</p>"
    + "</article><footer>Subscribe now to our newsletter</footer></body></html>"
)
FEED = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<rss xmlns:content="http://purl.org/rss/1.0/modules/content/" version="2.0">'
    "<channel><title>Harbour</title><link>https://harbour.test</link><language>en-GB</language>"
    "<item><title>Post one</title><link>https://harbour.test/p/1</link><guid>one</guid>"
    "<pubDate>Sat, 10 Oct 2026 12:00:00 GMT</pubDate>"
    f"<content:encoded><![CDATA[{RICH}]]></content:encoded></item>"
    "<item><title>Post two</title><link>https://harbour.test/p/2</link><guid>two</guid>"
    "<pubDate>Sat, 10 Oct 2026 12:30:00 GMT</pubDate>"
    "<description><![CDATA[A short summary for the card.]]></description></item>"
    "</channel></rss>"
).encode()


def _digest(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode()).hexdigest()


GOLDEN = {
    "rich": (11, "1583311220a34e8ef3213824aca21a85a646d9d7f3dfbcb99581a6476d53fd85"),
    "ars-story": (6, "944b421939399ca086b79fddf590fd810b9d209c4a0ac6d6fe73bd787842fc86"),
    "bbc-story": (7, "44c981479fc150d9401abdc95336cc6097580f8e5482fb033fd21b56691c8956"),
    "paywalled-story": (7, "5b9d1a24beaf07fb2fbb86625d6a96e5297c2c13cfe4c87bf0e38400954f2b22"),
}
FEED_GOLDEN = (1, "b5ff4b954a6e3e008db1049a7be2e8b47d93bfb0f19e726fbea830d7eac10c83")


def test_extraction_does_not_compute_the_unused_fingerprint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    core = importlib.import_module("trafilatura.core")
    original = core.content_fingerprint
    calls: list[str] = []

    def spy(content: str) -> str:
        calls.append(content)
        return original(content)

    monkeypatch.setattr(core, "content_fingerprint", spy)
    blocks = feedparse.article_blocks(RICH, "https://example.test/story", page=True)
    assert len(blocks) == GOLDEN["rich"][0]
    assert calls == []


def test_the_fast_path_matches_trafilatura_extract() -> None:
    bodies = [
        RICH,
        *STORIES.values(),
        "<p>" + "word " * 100 + "</p>",
        "<html><body><article>too short</article></body></html>",
        "",
    ]
    for body in bodies:
        page = feedparse._links_as_text(body)
        expected = trafilatura.extract(
            page,
            url="https://example.test/a",
            output_format="html",
            include_images=True,
            include_links=False,
            include_tables=True,
            include_formatting=False,
            favor_precision=True,
        )
        assert feedparse._extract_html(page, "https://example.test/a") == expected


def test_golden_blocks_are_byte_identical() -> None:
    outputs = {
        "rich": feedparse.article_blocks(RICH, "https://example.test/story", page=True),
        **{
            name: feedparse.article_blocks(html, f"https://{name}.example/story", page=True)
            for name, html in STORIES.items()
        },
    }
    for name, (count, digest) in GOLDEN.items():
        assert (len(outputs[name]), _digest(outputs[name])) == (count, digest), name
    parsed = feedparse.parse_feed(FEED)
    assert isinstance(parsed, list)
    assert (len(parsed), _digest(parsed)) == FEED_GOLDEN
    for name, html in STORIES.items():
        feed_blocks = feedparse.article_blocks(html, f"https://{name}.example/story", page=False)
        assert feed_blocks == outputs[name]


def test_subhead_detection_is_unchanged_without_bold() -> None:
    assert html_to_blocks("<p>Ordinary prose without bold stays a paragraph.</p>") == [
        {"kind": "paragraph", "text": "Ordinary prose without bold stays a paragraph."}
    ]
    assert html_to_blocks("<p>Read <b>bold lead-in</b> then ordinary prose continues.</p>") == [
        {"kind": "paragraph", "text": "Read bold lead-in then ordinary prose continues."}
    ]
    assert html_to_blocks("<p><b>All bold title without stop</b></p>") == [
        {"kind": "heading", "level": 3, "text": "All bold title without stop"}
    ]
    assert html_to_blocks("<p><b>All bold title with full stop.</b></p>")[0]["kind"] == "paragraph"
