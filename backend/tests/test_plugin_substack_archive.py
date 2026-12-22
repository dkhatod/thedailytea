"""Substack archive pagination and stated unverified rows (brief grab-completeness-2)."""

from __future__ import annotations

import httpx2 as httpx
import pytest

from app.plugins.host import PluginHost
from app.services.ingest import HostContext
from tests.feeds import REPO_ROOT, feed

FEED_URL = "https://demo.substack.com/feed"
POSTS = (("free-post", "Free post"), ("paid-post", "Paid post"), ("founders", "Founders"))
ARCHIVE = [
    {"slug": "free-post", "audience": "everyone"},
    {"slug": "paid-post", "audience": "only_paid"},
    {"slug": "founders", "audience": "founding"},
]


@pytest.fixture(scope="module")
def substack():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "substack").module


class _Base:
    def __init__(self, document: bytes) -> None:
        self.document = document
        self.urls: list[str] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.urls.append(str(request.url))
        if request.url.path == "/feed":
            return httpx.Response(200, content=self.document)
        return httpx.Response(404)

    def ctx(self) -> HostContext:
        transport = httpx.MockTransport(self.handler)
        return HostContext(http=httpx.AsyncClient(transport=transport, follow_redirects=True))


def titles(result) -> list[str]:
    assert isinstance(result, list), result
    return sorted(item["title"] for item in result)


def claim(item) -> dict[str, object]:
    return item["payload"]["paywall"]


def unverified(ctx: HostContext) -> object:
    accounting = ctx.state.get("accounting")
    assert isinstance(accounting, dict), accounting
    return accounting["unverified"]


class _PagedArchive(_Base):
    """Serves archive pages keyed by query string, recording every URL."""

    def __init__(self, document: bytes, pages: dict[str, httpx.Response]) -> None:
        super().__init__(document)
        self.pages = pages

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/archive":
            self.urls.append(str(request.url))
            query = request.url.query.decode() or "page1"
            return self.pages.get(query, self.pages.get("page1", httpx.Response(400)))
        return super().handler(request)


async def test_the_archive_pages_beyond_the_newest_25_to_classify_every_post(substack) -> None:
    """A cursor page answers the posts the first 25 rows did not: all are classified."""
    pages = {
        "sort=new&limit=25": httpx.Response(
            200, json={"posts": ARCHIVE[:1], "next_cursor": "cursor-2"}
        ),
        "sort=new&limit=25&cursor=cursor-2": httpx.Response(
            200, json={"posts": ARCHIVE[1:], "next_cursor": None}
        ),
    }
    web = _PagedArchive(feed(*POSTS, generator="Substack"), pages)
    result = await substack.fetch(web.ctx(), {"url": FEED_URL, "include_paid": True})
    assert titles(result) == ["Founders", "Free post", "Paid post"]
    by_slug = {item["url"].rsplit("/", 1)[-1]: claim(item)["state"] for item in result}
    assert by_slug == {"free-post": "free", "paid-post": "paid", "founders": "paid"}
    assert any("cursor=cursor-2" in url for url in web.urls), web.urls


async def test_unverified_archive_rows_are_stated_owed(substack) -> None:
    """The archive stopped after one page: every post it could not classify is counted."""
    web = _PagedArchive(
        feed(*POSTS, generator="Substack"),
        {"sort=new&limit=25": httpx.Response(200, json={"posts": ARCHIVE[:1]})},
    )
    ctx = web.ctx()
    result = await substack.fetch(ctx, {"url": FEED_URL, "include_paid": True})
    assert titles(result) == ["Founders", "Free post", "Paid post"]
    accounting = ctx.state.get("accounting")
    assert isinstance(accounting, dict)
    assert accounting["unverified"] == 2
    assert accounting["skipped_by_budget"] == 2


async def test_a_no_cursor_archive_makes_exactly_one_archive_request(substack) -> None:
    """No envelope cursor: do not guess `&offset=25`; one request, the rest unverified."""
    web = _PagedArchive(
        feed(*POSTS, generator="Substack"),
        {"sort=new&limit=25": httpx.Response(200, json={"posts": ARCHIVE[:1]})},
    )
    ctx = web.ctx()
    result = await substack.fetch(ctx, {"url": FEED_URL, "include_paid": True})
    archive_urls = [url for url in web.urls if "/api/v1/archive" in url]
    assert archive_urls == ["https://demo.substack.com/api/v1/archive?sort=new&limit=25"]
    assert unverified(ctx) == 2
    assert titles(result) == ["Founders", "Free post", "Paid post"]


async def test_a_next_offset_envelope_follows_the_offset_page(substack) -> None:
    """An envelope-stated integer `next_offset` is the next page's query."""
    pages = {
        "sort=new&limit=25": httpx.Response(200, json={"posts": ARCHIVE[:1], "next_offset": 25}),
        "sort=new&limit=25&offset=25": httpx.Response(
            200, json={"posts": ARCHIVE[1:], "next_offset": None}
        ),
    }
    web = _PagedArchive(feed(*POSTS, generator="Substack"), pages)
    ctx = web.ctx()
    result = await substack.fetch(ctx, {"url": FEED_URL, "include_paid": True})
    assert titles(result) == ["Founders", "Free post", "Paid post"]
    assert any(url.endswith("limit=25&offset=25") for url in web.urls), web.urls
    assert unverified(ctx) == 0


async def test_a_string_next_envelope_follows_the_cursor(substack) -> None:
    """An envelope-stated string `next` cursor is followed as `&cursor=`."""
    pages = {
        "sort=new&limit=25": httpx.Response(
            200, json={"posts": ARCHIVE[:1], "next": "page-2-token"}
        ),
        "sort=new&limit=25&cursor=page-2-token": httpx.Response(
            200, json={"posts": ARCHIVE[1:], "next": None}
        ),
    }
    web = _PagedArchive(feed(*POSTS, generator="Substack"), pages)
    ctx = web.ctx()
    result = await substack.fetch(ctx, {"url": FEED_URL, "include_paid": True})
    assert titles(result) == ["Founders", "Free post", "Paid post"]
    assert any(url.endswith("limit=25&cursor=page-2-token") for url in web.urls), web.urls
    assert unverified(ctx) == 0
