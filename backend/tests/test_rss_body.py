"""The RSS plugin's HTML-to-blocks converter (ADR-0010). No network."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.plugins.host import PluginHost

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def rss():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "rss").module


def test_paragraph(rss) -> None:
    assert rss.html_to_blocks("<p>Hello <b>world</b></p>") == [
        {"kind": "paragraph", "text": "Hello world"}
    ]


def test_headings(rss) -> None:
    assert rss.html_to_blocks("<h2>Section</h2><p>text</p>") == [
        {"kind": "heading", "level": 2, "text": "Section"},
        {"kind": "paragraph", "text": "text"},
    ]


def test_image_with_alt(rss) -> None:
    assert rss.html_to_blocks(
        '<p>a</p><figure><img src="https://x.test/y.png" alt="pic"></figure>'
    ) == [
        {"kind": "paragraph", "text": "a"},
        {"kind": "image", "url": "https://x.test/y.png", "alt": "pic"},
    ]


def test_lists_ordered_and_nested_flatten(rss) -> None:
    assert rss.html_to_blocks(
        "<ol><li>one<ul><li>sub</li></ul></li><li>two</li></ol>"
    ) == [{"kind": "list", "ordered": True, "items": ["one", "sub", "two"]}]


def test_quote_and_code(rss) -> None:
    assert rss.html_to_blocks(
        "<blockquote><p>quoted</p></blockquote><pre>def x():\n    return 1</pre>"
    ) == [
        {"kind": "quote", "text": "quoted"},
        {"kind": "code", "text": "def x():\n    return 1"},
    ]


def test_link_text_kept_url_dropped(rss) -> None:
    assert rss.html_to_blocks(
        '<p>see <a href="https://t.co/x">this tweet</a></p>'
    ) == [{"kind": "paragraph", "text": "see this tweet"}]


def test_entities_decoded(rss) -> None:
    assert rss.html_to_blocks("<p>Tom &amp; Jerry</p>") == [
        {"kind": "paragraph", "text": "Tom & Jerry"}
    ]


def test_malformed_html_does_not_raise(rss) -> None:
    assert rss.html_to_blocks("<p>unclosed <b>bold & amp") == [
        {"kind": "paragraph", "text": "unclosed bold & amp"}
    ]


def test_empty_and_wrapper_only(rss) -> None:
    assert rss.html_to_blocks("") == []
    assert rss.html_to_blocks("<div><section></section></div>") == []


def test_transparent_wrappers(rss) -> None:
    assert rss.html_to_blocks('<div><section><p>text</p></section></div>') == [
        {"kind": "paragraph", "text": "text"}
    ]
