"""Substack normalization, canonical URLs and config hashing (pure; no database)."""

from __future__ import annotations

import pytest

from app.core.sources import InvalidSourceError, config_hash, identity_config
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


def test_config_hash_ignores_key_order() -> None:
    assert config_hash({"a": 1, "url": "x"}) == config_hash({"url": "x", "a": 1})
    assert config_hash({"url": "x"}) != config_hash({"url": "y"})


def test_identity_config_keeps_only_the_url() -> None:
    assert identity_config({"url": "https://a.example/feed", "full_text": False}) == {
        "url": "https://a.example/feed"
    }


def test_differing_extraction_settings_do_not_change_identity() -> None:
    """The whole point of docs/adr/0013: editing a setting must never look
    like a different source to the `(user_id, plugin_id, config_hash)` dedup
    index."""
    base = {"url": "https://a.example/feed"}
    full = {**base, "full_text": True, "include_images": True}
    summary_only = {**base, "full_text": False, "include_images": False}
    assert config_hash(identity_config(full)) == config_hash(identity_config(summary_only))
    assert config_hash(identity_config(full)) == config_hash(identity_config(base))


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
