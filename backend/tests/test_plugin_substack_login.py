"""Signed-in Substack reads: a reader's own login unlocks full paid posts (ADR-0044).

Shares the fake feed/archive harness and the `substack` fixture with
`test_plugin_substack`, so a paid-post claim is parsed by the very same code as
an archive claim.
"""

from __future__ import annotations

import json

import httpx2 as httpx
import pytest

from app.core.paywall import BodyState, PaywallState, Verdict, verdict
from app.plugins.host import PluginHost
from app.plugins.sdk import TypedFailure
from tests.feeds import REPO_ROOT, feed
from tests.test_plugin_substack import (
    FEED_URL,
    POSTS,
    FakeSubstack,
    facts,
)
from tests.test_plugin_substack import (
    substack as substack,  # the shared fixture; also a re-export for pytest
)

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
