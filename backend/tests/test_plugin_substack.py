"""The `substack` plugin classifies paid posts (ADR-0043, ADR-0061, ADR-0070).

Two requests per fetch: the feed, then Substack's archive endpoint, which says
each post's `audience`. Both are served by an `httpx.MockTransport` that
branches on the path. The archive is a proof, never a gate: see
`test_an_unreadable_archive_stores_every_post_unverified`.
"""

from __future__ import annotations

import json

import httpx
import pytest

from app.composition.paywall import BodyState, PaywallState, Verdict, classify, verdict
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

# A Substack-generated feed whose links are not `/p/<slug>` posts: an audience
# cannot be looked up for any of them, so the archive has nothing to answer.
NO_POST_LINK = (
    b"<rss version='2.0' xmlns:content='http://purl.org/rss/1.0/modules/content/'>"
    b"<channel><title>Demo</title><generator>Substack</generator>"
    b"<item><title>Moved</title><link>https://demo.substack.com/2026/11/moved</link>"
    b"<guid isPermaLink='false'>moved</guid>"
    b"<pubDate>Sat, 07 Nov 2026 10:00:00 GMT</pubDate>"
    b"<content:encoded><![CDATA[<p>Body.</p>]]></content:encoded></item>"
    b"</channel></rss>"
)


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


def claim(item) -> dict[str, object]:
    """The classification the plugin stored, as it is on the payload."""
    return item["payload"]["paywall"]


def facts(item):
    """The claim read the way the pipeline reads it, so the two cannot drift.

    `app.composition.paywall` owns the vocabulary; a plugin that writes a key or
    a value this parse does not recognise would store a claim nobody can print,
    and these assertions fail first.
    """
    parsed = classify(item["payload"])
    assert parsed is not None, "a Substack post must carry a classification"
    assert parsed.readable, f"the pipeline cannot read {claim(item)!r}"
    return parsed


async def test_only_free_posts_are_kept_by_default(substack) -> None:
    web = FakeSubstack(feed(*POSTS, generator="Substack"))
    result = await substack.fetch(web.ctx(), {"url": FEED_URL})
    assert titles(result) == ["Free post"]  # only_paid and founding are dropped
    # No `offset=0`: the host answers 400 for it, and the annotation is worth one
    # request without it.
    assert web.urls[1] == "https://demo.substack.com/api/v1/archive?sort=new&limit=25"


async def test_include_paid_keeps_paid_posts_and_asks_the_archive(substack) -> None:
    """On, the previews are stored; the paper refuses them, not the plugin.

    The archive is still asked: a free post must keep printing, and only the
    archive can prove which posts are free (docs/adr/0070).
    """
    web = FakeSubstack(feed(*POSTS, generator="Substack"))
    result = await substack.fetch(web.ctx(), {"url": FEED_URL, "include_paid": True})
    assert titles(result) == ["Founders", "Free post", "Paid post"]
    assert web.urls[-1].startswith("https://demo.substack.com/api/v1/archive?")


async def test_only_free_audience_counts_as_free(substack) -> None:
    archive = httpx.Response(200, json=[{"slug": "free-post", "audience": "only_free"}])
    web = FakeSubstack(feed(("free-post", "Free post"), generator="Substack"), archive)
    assert titles(await substack.fetch(web.ctx(), {"url": FEED_URL})) == ["Free post"]


async def test_a_post_the_archive_does_not_list_is_kept_and_marked_unverified(
    substack,
) -> None:
    """Silence proves nothing, so the post is kept and refuses to print.

    The archive answers one page of the newest 25 (no `offset`), so a post it
    does not mention may be old, or may be newer than its snapshot. The plugin
    stores what it read and says it could not prove it; the paper refuses it and
    the edition's source snapshot counts it (docs/adr/0070).
    """
    web = FakeSubstack(feed(*POSTS, ("unlisted", "Unlisted"), generator="Substack"))
    result = await substack.fetch(web.ctx(), {"url": FEED_URL})
    assert titles(result) == ["Free post", "Unlisted"]
    unlisted = next(item for item in result if item["title"] == "Unlisted")
    assert claim(unlisted) == {"state": "unverified", "body": "unknown", "audience": None}


async def test_a_feed_substack_did_not_generate_carries_no_claim(substack) -> None:
    """A publication that left Substack (e.g. for Ghost) has no Substack paywall."""
    web = FakeSubstack(feed(*POSTS, generator="Ghost 6.73"))
    result = await substack.fetch(web.ctx(), {"url": FEED_URL})
    assert titles(result) == ["Founders", "Free post", "Paid post"]
    assert web.urls == [FEED_URL]
    assert all("paywall" not in item["payload"] for item in result)


@pytest.mark.parametrize(
    "archive",
    [
        httpx.Response(400),
        httpx.Response(429),
        httpx.Response(500),
        httpx.Response(200, content=b"<html>not json</html>"),
        httpx.Response(200, json={"posts": "not a list"}),
    ],
)
async def test_an_unreadable_archive_stores_every_post_unverified(substack, archive) -> None:
    """The paid proof is lost, so the plugin says so and prints nothing itself.

    It used to fail the run: five sources fetched perfectly and showed an error
    instead, because a lookup nobody can act on was treated as the source's own
    failure (docs/adr/0061). It still does not fail the run; now it also does
    not claim a body is whole (docs/adr/0070).
    """
    web = FakeSubstack(feed(*POSTS, generator="Substack"), archive)
    result = await substack.fetch(web.ctx(), {"url": FEED_URL})
    assert titles(result) == ["Founders", "Free post", "Paid post"]
    assert {claim(item)["state"] for item in result} == {"unverified"}
    assert {claim(item)["body"] for item in result} == {"unknown"}


async def test_an_archive_network_failure_is_a_lost_proof_not_a_failed_source(
    substack,
) -> None:
    """A refused request and an unreachable host are the same answer: nothing.

    The exception must not escape the plugin: the ingest host would turn it into
    `unreachable` and mark a source failed whose feed fetched perfectly
    (docs/adr/0061), and the posts would not even be stored for the count.
    """
    document = feed(*POSTS, generator="Substack")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/feed":
            return httpx.Response(200, content=document)
        raise httpx.ConnectError("no route to host", request=request)

    ctx = HostContext(
        http=httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=True)
    )
    result = await substack.fetch(ctx, {"url": FEED_URL})
    assert titles(result) == ["Founders", "Free post", "Paid post"]
    assert {claim(item)["state"] for item in result} == {"unverified"}


async def test_the_archive_is_not_asked_when_it_cannot_change_the_answer(substack) -> None:
    """No posts, or no post links, is nothing to classify: no second request."""
    empty = FakeSubstack(feed(generator="Substack"))
    assert await substack.fetch(empty.ctx(), {"url": FEED_URL}) == []
    assert empty.urls == [FEED_URL]

    moved = FakeSubstack(NO_POST_LINK)
    assert titles(await substack.fetch(moved.ctx(), {"url": FEED_URL})) == ["Moved"]
    assert moved.urls == [FEED_URL]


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


# --- What the plugin stores about a paywall (ADR-0070) ----------------------------


async def test_a_free_post_is_stored_free_and_whole(substack) -> None:
    web = FakeSubstack(feed(("free-post", "Free post"), generator="Substack"))
    result = await substack.fetch(web.ctx(), {"url": FEED_URL})
    assert isinstance(result, list)
    assert claim(result[0]) == {"state": "free", "body": "full", "audience": "everyone"}
    assert facts(result[0]).state is PaywallState.FREE
    assert facts(result[0]).body is BodyState.FULL
    assert verdict(facts(result[0])) is Verdict.PRINTABLE


async def test_a_paid_preview_is_stored_paid_and_unprintable(substack) -> None:
    """`include_paid` on without a login keeps the preview; the paper refuses it."""
    web = FakeSubstack(feed(*POSTS, generator="Substack"))
    result = await substack.fetch(web.ctx(), {"url": FEED_URL, "include_paid": True})
    assert isinstance(result, list)
    by_title = {item["title"]: item for item in result}
    assert claim(by_title["Paid post"]) == {
        "state": "paid",
        "body": "preview",
        "audience": "only_paid",
    }
    assert verdict(facts(by_title["Paid post"])) is Verdict.REFUSED_PAID
    assert verdict(facts(by_title["Free post"])) is Verdict.PRINTABLE


async def test_a_proven_paid_post_is_not_stored_unless_include_paid(substack) -> None:
    """Default off keeps ADR-0043's promise: the store holds no paid preview."""
    web = FakeSubstack(feed(*POSTS, generator="Substack"))
    result = await substack.fetch(web.ctx(), {"url": FEED_URL})
    assert isinstance(result, list)
    assert titles(result) == ["Free post"]


async def test_a_summary_only_source_still_classifies(substack) -> None:
    """`full_text` off asks for a summary, not for half a story: no body either way."""
    web = FakeSubstack(feed(("free-post", "Free post"), generator="Substack"))
    result = await substack.fetch(web.ctx(), {"url": FEED_URL, "full_text": False})
    assert isinstance(result, list)
    assert facts(result[0]).body is BodyState.FULL


async def test_the_archive_reads_the_envelope_the_host_sends_now(substack) -> None:
    """`{"posts": [...]}` is what the endpoint answers since 2026-11-07.

    A bare list was the shape before that, and it is still read: neither shape
    may decide whether a source works.
    """
    archive = httpx.Response(200, json={"posts": [{"slug": "paid-post", "audience": "only_paid"}]})
    web = FakeSubstack(feed(("paid-post", "Paid post"), generator="Substack"), archive)
    assert await substack.fetch(web.ctx(), {"url": FEED_URL}) == []


async def test_the_owner_s_publications_ask_the_archive_the_way_it_wants(substack) -> None:
    """The shape that failed five sources on a fresh account (2026-11-07).

    `?sort=new&offset=0&limit=50` was answered `400 Invalid value` for `offset`,
    so every Substack source failed with "Could not be reached" while its feed
    fetched perfectly. The request no longer sends `offset=0`, and the envelope
    is read, so the same source answers with posts.
    """
    archive = httpx.Response(200, json={"posts": ARCHIVE})
    web = FakeSubstack(feed(*POSTS, generator="Substack"), archive)

    result = await substack.fetch(web.ctx(), {"url": FEED_URL})

    assert titles(result) == ["Free post"]
    assert web.urls[1] == "https://demo.substack.com/api/v1/archive?sort=new&limit=25"


# --- A writer's profile (ADR-0077) ------------------------------------------------


class FakeProfile(FakeSubstack):
    """Answers Substack's public profile lookup on substack.com, then the feed
    and archive on whichever publication host the profile names."""

    def __init__(self, profile: httpx.Response, document: bytes | None = None) -> None:
        super().__init__(document or feed(("free-post", "Free post"), generator="Substack"))
        self.profile = profile

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "substack.com":
            self.urls.append(str(request.url))
            if request.url.path.endswith("/public_profile"):
                return self.profile
            return httpx.Response(404)
        return super().handler(request)


def profile(publication: object) -> httpx.Response:
    return httpx.Response(200, json={"handle": "writer", "primaryPublication": publication})


@pytest.mark.parametrize(
    ("publication", "feed_url"),
    [
        (
            {"subdomain": "writersdesk", "custom_domain": None},
            "https://writersdesk.substack.com/feed",
        ),
        (
            {"subdomain": "writersdesk", "custom_domain": "www.Writers.Example"},
            "https://www.writers.example/feed",
        ),
    ],
)
async def test_a_profile_follows_the_publication_it_writes(substack, publication, feed_url) -> None:
    """The handle (`writer`) is not the publication (`writersdesk`): the profile's
    own `primaryPublication` says which feed to read."""
    web = FakeProfile(profile(publication))
    result = await substack.fetch(web.ctx(), {"url": "https://substack.com/@writer"})
    assert titles(result) == ["Free post"]
    assert web.urls[0] == "https://substack.com/api/v1/user/writer/public_profile"
    assert web.urls[1] == feed_url
    # The paid-post proof is asked of the publication, not of substack.com.
    assert web.urls[2].startswith(feed_url.removesuffix("/feed") + "/api/v1/archive?")


@pytest.mark.parametrize(
    ("answer", "failure"),
    [
        (
            httpx.Response(404, json={"error": "profile not found", "type": "single"}),
            TypedFailure("not_found", "substack profile not found"),
        ),
        (profile(None), TypedFailure("not_found", "substack profile has no publication")),
        (
            profile({"subdomain": "bad host!"}),
            TypedFailure("not_found", "substack profile has no publication"),
        ),
        (
            httpx.Response(200, content=b"<html>"),
            TypedFailure("parse_error", "substack profile is not JSON"),
        ),
        (httpx.Response(503), TypedFailure("unreachable", "http 503")),
    ],
)
async def test_a_profile_that_names_no_publication_fails_typed(substack, answer, failure) -> None:
    web = FakeProfile(answer)
    assert await substack.fetch(web.ctx(), {"url": "https://substack.com/@writer"}) == failure
    assert len(web.urls) == 1  # no feed is read for a profile with no publication


# --- Archive pagination and stated unverified rows (grab-completeness-2) -----------------


class _PagedArchive(FakeSubstack):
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
    by_slug = {
        item["url"].rsplit("/", 1)[-1]: claim(item)["state"] for item in result
    }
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
