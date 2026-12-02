"""Substack normalization, canonical URLs and config hashing (pure; no database)."""

from __future__ import annotations

import pytest

from app.core.sources import InvalidSourceError, NoPluginError
from app.core.sources.canonical import canonical_url
from app.core.sources.substack import normalize_substack


@pytest.mark.parametrize(
    "raw",
    [
        "astralcodexten",
        "@astralcodexten",
        "  AstralCodexTen ",
        "astralcodexten.substack.com",
        "www.astralcodexten.substack.com",
        "https://astralcodexten.substack.com",
        "https://astralcodexten.substack.com/p/some-post?utm_source=x",
        "http://astralcodexten.substack.com/feed",
    ],
)
def test_handle_host_and_url_normalize_to_one_feed(raw: str) -> None:
    result = normalize_substack(raw)
    assert result.feed_url == "https://astralcodexten.substack.com/feed"
    assert result.alias == "astralcodexten"
    assert result.name == "astralcodexten"


def test_custom_domain_keeps_its_host() -> None:
    result = normalize_substack("https://www.slowboring.com/p/a-post")
    assert result.feed_url == "https://www.slowboring.com/feed"
    assert result.alias == "slowboring"


@pytest.mark.parametrize(
    "raw",
    [
        "https://open.substack.com/pub/astralcodexten/p/some-post?r=1",
        "open.substack.com/pub/astralcodexten",
    ],
)
def test_an_app_share_link_names_its_publication(raw: str) -> None:
    """ADR-0077: the Substack app's share link carries the publication's name."""
    assert normalize_substack(raw).feed_url == "https://astralcodexten.substack.com/feed"


@pytest.mark.parametrize(
    "raw",
    [
        "https://substack.com/@CaseyNewton",
        "substack.com/@caseynewton/posts",
        "https://www.substack.com/@caseynewton?utm_source=profile",
    ],
)
def test_a_profile_link_is_stored_as_the_profile(raw: str) -> None:
    """A writer's `@name` is not always their publication's address, and the API
    never fetches, so the profile itself is the source: the plugin looks up its
    publication on each fetch (ADR-0077)."""
    result = normalize_substack(raw)
    assert result.feed_url == "https://substack.com/@caseynewton"
    assert (result.alias, result.name) == ("caseynewton", "caseynewton")


@pytest.mark.parametrize(
    "raw",
    [
        "https://substack.com/home/post/p-12345",
        "https://substack.com/",
        "https://substack.com/@",
        "https://open.substack.com/",
        "https://open.substack.com/pub/",
    ],
)
def test_a_substack_page_that_names_no_publication_says_what_to_paste(raw: str) -> None:
    with pytest.raises(InvalidSourceError) as exc:
        normalize_substack(raw)
    assert "substack.com/@name" in str(exc.value)


def test_alias_fits_the_profile_sources_check() -> None:
    result = normalize_substack("a" * 60)
    assert len(result.alias) <= 32
    assert result.alias[0].isalnum()


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "not a handle!",
        "ftp://example.com/feed",
        "https://user:pw@example.substack.com",
        "https://example.substack.com:8443",
        "https://example.substack.com:notaport",
        "https://localhost/feed",
        "https://127.0.0.1/feed",
        "https://-bad.substack.com",
    ],
)
def test_garbage_is_rejected_with_a_stable_code(raw: str) -> None:
    with pytest.raises(InvalidSourceError) as exc:
        normalize_substack(raw)
    assert exc.value.code == "invalid_source"
    assert exc.value.http_status == 422


def test_canonical_url_drops_tracking_fragment_and_trailing_slash() -> None:
    assert (
        canonical_url("HTTPS://Example.COM:443/p/post/?utm_source=x&id=3#comments")
        == "https://example.com/p/post?id=3"
    )


def test_canonical_url_is_none_for_no_url_or_non_web() -> None:
    assert canonical_url(None) is None
    assert canonical_url("") is None
    assert canonical_url("mailto:a@example.com") is None
    assert canonical_url("https://example.com:badport/") is None




def test_a_feed_link_keeps_its_path_and_names_the_site() -> None:
    from app.core.sources.feed import normalize_feed

    result = normalize_feed("https://www.simonwillison.net/atom/everything/#top")
    assert result.feed_url == "https://www.simonwillison.net/atom/everything/"
    assert (result.alias, result.name) == ("simonwillison", "simonwillison")


def test_a_feed_link_without_a_scheme_is_https() -> None:
    from app.core.sources.feed import normalize_feed

    assert normalize_feed("hnrss.org/frontpage").feed_url == "https://hnrss.org/frontpage"


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "ftp://example.com/feed",
        "https://user:pw@example.com/feed",
        "not a link",
        "localhost",
    ],
)
def test_a_feed_link_that_cannot_be_public_is_rejected(raw: str) -> None:
    from app.core.sources.feed import normalize_feed

    with pytest.raises(InvalidSourceError):
        normalize_feed(raw)


@pytest.mark.parametrize(
    "link",
    [
        "https://www.youtube.com/@someone",
        "youtu.be/abc",
        "https://open.spotify.com/show/1",
        "vimeo.com/123",
        "https://www.facebook.com/somepage",
        "https://www.facebook.com/feed",  # a page called "feed", not a feed
        "instagram.com/someone",
        "https://www.linkedin.com/in/someone",
        "https://x.com/someone/rss",
        "https://www.amazon.com/dp/B000",
        "https://www.google.com/search?q=rss",
        "https://discord.gg/abc",
    ],
)
def test_a_link_to_a_platform_with_no_plugin_is_refused_as_a_feed_and_as_a_substack(
    link: str,
) -> None:
    from app.core.sources.feed import normalize_feed

    with pytest.raises(NoPluginError) as feed_error:
        normalize_feed(link)
    assert "No plugin found for" in str(feed_error.value)
    with pytest.raises(NoPluginError):
        normalize_substack(link)


def test_a_look_alike_host_is_not_mistaken_for_a_blocked_platform() -> None:
    from app.core.sources.feed import normalize_feed

    # "notyoutube.com" is not a subdomain of youtube.com.
    assert normalize_feed("https://notyoutube.com/feed").feed_url == "https://notyoutube.com/feed"


@pytest.mark.parametrize(
    "link",
    [
        "https://www.youtube.com/feeds/videos.xml?channel_id=UCabc123",
        "https://news.google.com/rss",
        "https://vimeo.com/channels/staffpicks/videos/rss",
    ],
)
def test_a_blocked_site_that_serves_feeds_is_tried_when_the_address_is_a_feed(link: str) -> None:
    from app.core.sources.feed import normalize_feed

    assert normalize_feed(link).feed_url.startswith("https://")


def test_the_same_sites_are_still_refused_as_a_substack() -> None:
    # A Substack is always `https://<host>/feed`, so a feed address earns nothing here.
    with pytest.raises(NoPluginError):
        normalize_substack("https://www.youtube.com/feeds/videos.xml?channel_id=UCabc123")
