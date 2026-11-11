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


# --- Signed in: the reader's own login reads paid posts in full (ADR-0044) ---------

COOKIE = "s%3Acookie-value-not-for-display.abc123"
FULL = {
    "paid-post": "<p>The whole paid post, every paragraph of it.</p><p>Second part.</p>",
    "founders": "<p>The founders' letter in full.</p>",
}


PROFILE = "https://demo.substack.com/api/v1/user/profile/self"


class SignedInSubstack(FakeSubstack):
    """Also serves the login check and `/api/v1/posts/<slug>`, and records
    each request's Cookie. `profile` is the login check's answer."""

    def __init__(
        self,
        posts: dict[str, httpx.Response] | None = None,
        profile: httpx.Response | None = None,
    ) -> None:
        super().__init__(feed(*POSTS, generator="Substack"))
        self.posts = posts or {
            slug: httpx.Response(200, json={"slug": slug, "body_html": html})
            for slug, html in FULL.items()
        }
        self.profile = profile or httpx.Response(200, json={"id": 1})
        self.cookies: list[tuple[str, str | None]] = []  # (url, Cookie header)

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.cookies.append((str(request.url), request.headers.get("cookie")))
        if request.url.path == "/api/v1/user/profile/self":
            return self.profile
        if request.url.path.startswith("/api/v1/posts/"):
            self.urls.append(str(request.url))
            slug = request.url.path.rsplit("/", 1)[-1]
            return self.posts.get(slug, httpx.Response(404))
        return super().handler(request)


def signed_in(**extra: object) -> dict[str, object]:
    return {"url": FEED_URL, "include_paid": True, "session_cookie": COOKIE, **extra}


def body_text(item) -> str:
    return " ".join(str(block.get("text", "")) for block in item["payload"].get("body", []))


async def test_signed_in_paid_posts_come_in_full(substack) -> None:
    web = SignedInSubstack()
    result = await substack.fetch(web.ctx(), signed_in())
    assert isinstance(result, list)
    by_title = {item["title"]: item for item in result}
    assert "every paragraph of it" in body_text(by_title["Paid post"])
    assert "Second part." in body_text(by_title["Paid post"])
    assert "in full" in body_text(by_title["Founders"])
    assert body_text(by_title["Free post"]) == "Body of Free post."  # the feed body, untouched
    assert by_title["Paid post"]["payload"]["summary"].startswith("The whole paid post")


async def test_the_login_goes_only_to_the_check_and_post_reads_on_the_feed_host(
    substack,
) -> None:
    web = SignedInSubstack()
    await substack.fetch(web.ctx(), signed_in())
    with_cookie = sorted(url for url, cookie in web.cookies if cookie)
    assert with_cookie == [
        "https://demo.substack.com/api/v1/posts/founders",
        "https://demo.substack.com/api/v1/posts/paid-post",
        PROFILE,
    ]  # not the feed, not the archive, not the free post
    assert all(cookie == f"substack.sid={COOKIE}" for _, cookie in web.cookies if cookie)
    assert all(COOKIE not in url for url, _ in web.cookies)  # never in a URL


async def test_the_login_never_reaches_an_item(substack) -> None:
    result = await substack.fetch(SignedInSubstack().ctx(), signed_in())
    assert COOKIE not in json.dumps(result, default=str)


@pytest.mark.parametrize(
    "config",
    [
        {"url": FEED_URL, "include_paid": True},  # no login: previews, as before
        {"url": FEED_URL, "session_cookie": COOKIE},  # paid posts are skipped anyway
        {"url": FEED_URL, "include_paid": True, "session_cookie": COOKIE, "full_text": False},
    ],
)
async def test_no_post_is_read_unless_signed_in_with_paid_posts_on(substack, config) -> None:
    web = SignedInSubstack()
    await substack.fetch(web.ctx(), config)
    assert not any("/api/v1/posts/" in url for url, _ in web.cookies)


@pytest.mark.parametrize("status", [401, 403])
async def test_a_refused_login_fails_the_run_without_naming_it(substack, status) -> None:
    web = SignedInSubstack({"paid-post": httpx.Response(status)})
    result = await substack.fetch(web.ctx(), signed_in())
    assert isinstance(result, TypedFailure)
    assert result.kind == "auth_required"
    assert COOKIE not in result.detail


@pytest.mark.parametrize("status", [401, 403])
async def test_an_expired_login_is_caught_before_any_post_is_read(substack, status) -> None:
    """A post read with a bad login answers 200 with the preview, so the login
    is checked first: the reader sees the source needs a new one."""
    web = SignedInSubstack(profile=httpx.Response(status, json={"errors": [{"msg": "x"}]}))
    result = await substack.fetch(web.ctx(), signed_in())
    assert isinstance(result, TypedFailure)
    assert (result.kind, result.detail) == ("auth_required", "substack login rejected")
    assert not any("/api/v1/posts/" in url for url, _ in web.cookies)


async def test_a_login_check_server_error_still_reads_the_posts(substack) -> None:
    """A 5xx says nothing about the login; the post reads decide."""
    web = SignedInSubstack(profile=httpx.Response(503))
    result = await substack.fetch(web.ctx(), signed_in())
    assert isinstance(result, list)
    assert "in full" in body_text(next(i for i in result if i["title"] == "Founders"))


async def test_one_unreadable_post_keeps_its_preview(substack) -> None:
    web = SignedInSubstack(
        {
            "paid-post": httpx.Response(500),
            "founders": httpx.Response(200, json={"body_html": FULL["founders"]}),
        }
    )
    result = await substack.fetch(web.ctx(), signed_in())
    assert isinstance(result, list)
    by_title = {item["title"]: item for item in result}
    assert body_text(by_title["Paid post"]) == "Body of Paid post."  # the feed preview
    assert "in full" in body_text(by_title["Founders"])


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, content=b"<html>not json</html>"),
        httpx.Response(200, json={"body_html": "   "}),
        httpx.Response(200, json=["not", "a", "post"]),
    ],
)
async def test_an_unusable_post_answer_keeps_the_preview(substack, response) -> None:
    web = SignedInSubstack({"paid-post": response, "founders": response})
    result = await substack.fetch(web.ctx(), signed_in())
    assert isinstance(result, list)
    assert {body_text(i) for i in result} == {
        "Body of Free post.",
        "Body of Paid post.",
        "Body of Founders.",
    }


async def test_a_signed_in_paid_post_is_stored_paid_and_printable(substack) -> None:
    """The reader paid for this body, and the body is whole, so the paper prints it."""
    result = await substack.fetch(SignedInSubstack().ctx(), signed_in())
    assert isinstance(result, list)
    by_title = {item["title"]: item for item in result}
    for title in ("Paid post", "Founders"):
        assert facts(by_title[title]).state is PaywallState.PAID
        assert facts(by_title[title]).body is BodyState.FULL
        assert verdict(facts(by_title[title])) is Verdict.PRINTABLE


async def test_a_signed_in_read_that_repeats_the_preview_proves_nothing(substack) -> None:
    """A login accepted but not entitled to the publication gets the preview back.

    The endpoint serves one of two shapes (ADR-0044), so a response that carries
    no more text than the feed did bought nothing: the claim stays `preview` and
    the paper refuses it, instead of printing a teaser as if it were whole
    (ADR-0070).
    """
    preview = "<p>Body of Paid post.</p>"  # exactly what the feed already carries
    web = SignedInSubstack({"paid-post": httpx.Response(200, json={"body_html": preview})})
    result = await substack.fetch(web.ctx(), signed_in())
    assert isinstance(result, list)
    paid = next(item for item in result if item["title"] == "Paid post")
    assert facts(paid).body is BodyState.PREVIEW
    assert verdict(facts(paid)) is Verdict.REFUSED_PAID


@pytest.mark.parametrize(
    "html",
    [
        "<p>A teaser.</p>",  # shorter than the feed preview
        "<p>Body of Paid post.</p><p>And a</p>",  # longer, but still cut off
    ],
)
async def test_only_a_longer_body_counts_as_the_whole_post(substack, html) -> None:
    """A stricter answer than ADR-0044's docs allow is the safe direction."""
    web = SignedInSubstack({"paid-post": httpx.Response(200, json={"body_html": html})})
    result = await substack.fetch(web.ctx(), signed_in())
    assert isinstance(result, list)
    paid = next(item for item in result if item["title"] == "Paid post")
    # The second shape is longer than the feed and does print: the evidence we
    # have is "more than anonymous", which is what the login can prove.
    expected = BodyState.FULL if "And a" in html else BodyState.PREVIEW
    assert facts(paid).body is expected


async def test_a_failed_signed_in_read_stores_a_preview_the_paper_refuses(substack) -> None:
    """Half a story is not a story: it keeps its preview and loses its print."""
    web = SignedInSubstack({"paid-post": httpx.Response(500)})
    result = await substack.fetch(web.ctx(), signed_in())
    assert isinstance(result, list)
    by_title = {item["title"]: item for item in result}
    assert facts(by_title["Paid post"]).body is BodyState.PREVIEW
    assert verdict(facts(by_title["Paid post"])) is Verdict.REFUSED_PAID


async def test_the_login_does_not_follow_a_redirect(substack) -> None:
    """httpx drops a Cookie header on redirect; the other host never sees it."""
    web = SignedInSubstack(
        {"paid-post": httpx.Response(302, headers={"Location": "https://elsewhere.example/x"})}
    )
    await substack.fetch(web.ctx(), signed_in())
    assert [cookie for url, cookie in web.cookies if "elsewhere.example" in url] == [None]


@pytest.mark.parametrize(
    ("pasted", "value"),
    [
        ("abc123", "abc123"),
        ("  substack.sid=abc123  ", "abc123"),
        ("", None),
        ("   ", None),
        ("abc; other=1", None),
        ("abc\r\nX-Injected: 1", None),
        (None, None),
    ],
)
def test_session_cookie_reads_what_a_browser_shows(substack, pasted, value) -> None:
    assert substack.session_cookie(pasted) == value


def test_manifest_schema_declares_the_login_as_a_secret() -> None:
    loaded, _ = PluginHost(REPO_ROOT / "plugins").discover()
    manifest = next(p for p in loaded if p.manifest.id == "substack").manifest
    assert manifest.timeout_s == 60
    schema = manifest.config_schema
    assert schema is not None
    properties = schema["properties"]
    assert isinstance(properties, dict)
    login = properties["session_cookie"]
    assert (login["type"], login["secret"]) == ("string", True)
    required = schema["required"]
    assert isinstance(required, list)
    assert "session_cookie" not in required  # optional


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
