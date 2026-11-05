"""The `substack` plugin skips paid posts (ADR-0027). No real network.

Two requests per fetch: the feed, then Substack's archive endpoint, which says
each post's `audience`. Both are served by an `httpx.MockTransport` that
branches on the path.
"""

from __future__ import annotations

import json

import httpx
import pytest

from app.plugins.host import PluginHost
from app.plugins.sdk import TypedFailure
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


class FakeSubstack:
    """Serves one feed and one archive response; records every URL asked for."""

    def __init__(self, document: bytes, archive: httpx.Response | None = None) -> None:
        self.document = document
        self.archive = archive or httpx.Response(200, json=ARCHIVE)
        self.urls: list[str] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.urls.append(str(request.url))
        if request.url.path == "/feed":
            return httpx.Response(200, content=self.document)
        if request.url.path == "/api/v1/archive":
            return self.archive
        return httpx.Response(404)

    def ctx(self) -> HostContext:
        transport = httpx.MockTransport(self.handler)
        return HostContext(http=httpx.AsyncClient(transport=transport, follow_redirects=True))


def titles(result) -> list[str]:
    assert isinstance(result, list), result
    return sorted(item["title"] for item in result)


async def test_only_free_posts_are_kept_by_default(substack) -> None:
    web = FakeSubstack(feed(*POSTS, generator="Substack"))
    result = await substack.fetch(web.ctx(), {"url": FEED_URL})
    assert titles(result) == ["Free post"]  # only_paid and founding are dropped
    assert web.urls[1] == "https://demo.substack.com/api/v1/archive?sort=new&offset=0&limit=50"


async def test_include_paid_keeps_everything_without_asking_the_archive(substack) -> None:
    web = FakeSubstack(feed(*POSTS, generator="Substack"))
    result = await substack.fetch(web.ctx(), {"url": FEED_URL, "include_paid": True})
    assert titles(result) == ["Founders", "Free post", "Paid post"]
    assert web.urls == [FEED_URL]


async def test_only_free_audience_counts_as_free(substack) -> None:
    archive = httpx.Response(200, json=[{"slug": "free-post", "audience": "only_free"}])
    web = FakeSubstack(feed(("free-post", "Free post"), generator="Substack"), archive)
    assert titles(await substack.fetch(web.ctx(), {"url": FEED_URL})) == ["Free post"]


async def test_a_post_the_archive_does_not_list_is_dropped(substack) -> None:
    """Fail closed: an unknown audience could be paid."""
    web = FakeSubstack(feed(*POSTS, ("unlisted", "Unlisted"), generator="Substack"))
    assert titles(await substack.fetch(web.ctx(), {"url": FEED_URL})) == ["Free post"]


async def test_a_feed_substack_did_not_generate_is_not_filtered(substack) -> None:
    """A publication that left Substack (e.g. for Ghost) has no Substack paywall."""
    web = FakeSubstack(feed(*POSTS, generator="Ghost 6.73"))
    result = await substack.fetch(web.ctx(), {"url": FEED_URL})
    assert titles(result) == ["Founders", "Free post", "Paid post"]
    assert web.urls == [FEED_URL]


@pytest.mark.parametrize(
    ("archive", "kind"),
    [
        (httpx.Response(429), "rate_limited"),
        (httpx.Response(500), "unreachable"),
        (httpx.Response(403), "auth_required"),
        (httpx.Response(200, content=b"<html>not json</html>"), "parse_error"),
        (httpx.Response(200, json={"posts": []}), "parse_error"),
    ],
)
async def test_an_unreadable_archive_fails_the_run(substack, archive, kind) -> None:
    """Never guess: without the archive, no post is known to be free."""
    web = FakeSubstack(feed(*POSTS, generator="Substack"), archive)
    result = await substack.fetch(web.ctx(), {"url": FEED_URL})
    assert isinstance(result, TypedFailure)
    assert result.kind == kind


async def test_the_archive_is_asked_on_the_host_the_feed_redirected_to(substack) -> None:
    custom = "https://www.custom.example/feed"
    document = feed(*POSTS, generator="Substack")
    urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        urls.append(str(request.url))
        if request.url.host == "demo.substack.com":
            return httpx.Response(301, headers={"Location": custom})
        if request.url.path == "/feed":
            return httpx.Response(200, content=document)
        return httpx.Response(200, content=json.dumps(ARCHIVE).encode())

    ctx = HostContext(
        http=httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=True)
    )
    assert titles(await substack.fetch(ctx, {"url": FEED_URL})) == ["Free post"]
    assert urls[-1].startswith("https://www.custom.example/api/v1/archive?")


async def test_feed_errors_map_like_rss(substack) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404)

    ctx = HostContext(http=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    result = await substack.fetch(ctx, {"url": FEED_URL})
    assert isinstance(result, TypedFailure)
    assert result.kind == "not_found"


async def test_settings_still_shape_extraction(substack) -> None:
    web = FakeSubstack(feed(("free-post", "Free post"), generator="Substack"))
    result = await substack.fetch(web.ctx(), {"url": FEED_URL, "full_text": False})
    assert isinstance(result, list)
    assert "body" not in result[0]["payload"]  # summary only, as for RSS


def test_post_slug_reads_only_post_links(substack) -> None:
    assert substack.post_slug({"url": "https://a.example/p/hello-world"}) == "hello-world"
    assert substack.post_slug({"url": "https://a.example/p/hello/extra"}) is None
    assert substack.post_slug({"url": "https://a.example/about"}) is None
    assert substack.post_slug({"url": ""}) is None


def test_manifest_schema_defaults_paid_posts_off() -> None:
    loaded, _ = PluginHost(REPO_ROOT / "plugins").discover()
    manifest = next(p for p in loaded if p.manifest.id == "substack").manifest
    schema = manifest.config_schema
    assert schema is not None
    properties = schema["properties"]
    assert isinstance(properties, dict)
    include_paid = properties["include_paid"]
    assert (include_paid["type"], include_paid["default"]) == ("boolean", False)
    assert include_paid["title"] == "Include paid posts"
    # Same identity key as RSS, so moving a source between them keeps config_hash.
    assert properties["url"]["readOnly"] is True
    assert schema["required"] == ["url"]
