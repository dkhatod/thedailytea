"""Paged feeds: follow the feed's own `rel="next"` pages, queue what is past the cap."""

from __future__ import annotations

from pathlib import Path

import httpx2 as httpx
import pytest

from app.plugins.host import PluginHost
from app.services.ingest import HostContext

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def rss():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "rss").module


def _ctx(handler) -> HostContext:
    return HostContext(http=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def paged_atom(*, base: str, next_href: str | None) -> bytes:
    link = f'<link rel="next" href="{next_href}"/>' if next_href else ""
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<feed xmlns="http://www.w3.org/2005/Atom">'
        f"<title>{base}</title>{link}"
        f"<entry><id>urn:{base}</id><title>{base} entry</title>"
        f'<link rel="alternate" href="https://paged.test/{base}"/>'
        "<published>2026-10-09T08:30:00Z</published>"
        f"<content><![CDATA[<p>Body of {base}.</p>]]></content></entry>"
        "</feed>"
    ).encode()


def test_a_next_link_is_read_from_atom_and_rss_documents(rss) -> None:
    from app.plugins import feedpages

    atom = paged_atom(base="page-2", next_href="/feed?page=3")
    assert (
        feedpages.next_page_url(atom, "https://paged.test/feed") == "https://paged.test/feed?page=3"
    )
    rss_doc = (
        b'<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
        b'<atom:link rel="next" href="https://wp.test/feed?paged=2"/>'
        b"<item><title>A</title><guid>a</guid><link>https://wp.test/a</link>"
        b"<description>Body text here.</description></item></channel></rss>"
    )
    assert (
        feedpages.next_page_url(rss_doc, "https://wp.test/feed") == "https://wp.test/feed?paged=2"
    )
    wp_after = (
        b'<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
        b'<atom:link rel="next" href="https://wp.test/wp-json/wp/v2/posts?after=2026-01-01T00:00:00"/>'
        b"<item><title>A</title><guid>a</guid><link>https://wp.test/a</link>"
        b"<description>Body text here.</description></item></channel></rss>"
    )
    assert feedpages.next_page_url(wp_after, "https://wp.test/feed") == (
        "https://wp.test/wp-json/wp/v2/posts?after=2026-01-01T00:00:00"
    )
    unpaged = (
        b"<rss version='2.0'><channel><title>Plain</title>"
        b"<item><title>A</title><guid>a</guid><link>https://plain.test/a</link>"
        b"<description>Body.</description></item></channel></rss>"
    )
    assert feedpages.next_page_url(unpaged, "https://plain.test/feed") is None


async def test_a_paged_feed_offers_its_older_items_and_queues_the_rest(rss) -> None:
    """Page 1 links page 2: both are offered now; a page past the cap stays queued for next run."""
    pages = {
        "https://paged.test/feed": paged_atom(base="page-1", next_href="/feed?page=2"),
        "https://paged.test/feed?page=2": paged_atom(base="page-2", next_href="/feed?page=3"),
        "https://paged.test/feed?page=3": paged_atom(base="page-3", next_href="/feed?page=4"),
        "https://paged.test/feed?page=4": paged_atom(base="page-4", next_href=None),
    }
    asked: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        return httpx.Response(200, content=pages[str(request.url)])

    ctx = _ctx(handler)
    items = await rss.fetch(
        ctx,
        {"url": "https://paged.test/feed", "full_text": True, "fetch_full_story": False},
    )
    assert [i["external_id"] for i in items] == ["urn:page-1", "urn:page-2", "urn:page-3"]
    account = ctx.state.get("accounting")
    assert isinstance(account, dict)
    assert account["paging"] == {
        "pages": 3,
        "offered": 3,
        "kept": 3,
        "queued_next": "https://paged.test/feed?page=4",
    }
    assert account["skipped_by_budget"] == 1, "the unread page is stated owed"

    # The next run continues the backlog: page 4 arrives from the saved link.
    asked.clear()
    items2 = await rss.fetch(
        ctx,
        {"url": "https://paged.test/feed", "full_text": True, "fetch_full_story": False},
    )
    assert "https://paged.test/feed?page=4" in asked
    assert "urn:page-4" in [i["external_id"] for i in items2]
    account2 = ctx.state.get("accounting")
    assert isinstance(account2, dict)
    assert account2["paging"]["queued_next"] is None
    assert account2["skipped_by_budget"] == 0
