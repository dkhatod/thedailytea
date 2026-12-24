"""Source identity rules: which config keys make two follows the same source.

The canonical-hash test travels with the rules it guards (docs/plugins.md).
"""

from __future__ import annotations

import pytest

from app.core.sources import config_hash, identity_config


def test_config_hash_ignores_key_order() -> None:
    assert config_hash({"a": 1, "url": "x"}) == config_hash({"url": "x", "a": 1})
    assert config_hash({"url": "x"}) != config_hash({"url": "y"})


def test_identity_config_keeps_only_the_url() -> None:
    assert identity_config("rss", {"url": "https://a.example/feed", "full_text": False}) == {
        "url": "https://a.example/feed"
    }


def test_identity_config_keeps_only_the_city_for_all_events() -> None:
    """One city is one source: everything else an all_events config holds is a
    setting and must not fork the dedup index."""
    config = {
        "city": "blacksburg",
        "window": "today",
        "limit": 10,
        "timezone": "America/New_York",
    }
    assert identity_config("all_events", config) == {"city": "blacksburg"}
    assert config_hash(identity_config("all_events", {"city": "blacksburg"})) != config_hash(
        identity_config("all_events", {"city": "charlottesville"})
    )


def test_identity_config_keeps_only_the_username_for_anilist() -> None:
    """One AniList user is one source: which parts it prints are settings (ADR-0045)."""
    config = {"username": "reader", "upcoming_days": 3, "trending_manga": True}
    assert identity_config("anilist", config) == {"username": "reader"}
    assert config_hash(identity_config("anilist", config)) == config_hash(
        identity_config("anilist", {"username": "reader"})
    )


def test_identity_config_keeps_only_the_address_for_youtube() -> None:
    """A YouTube source is its channel or playlist address; the video count and
    the API key are settings and a secret, never identity (ADR-0046)."""
    config = {"url": "https://www.youtube.com/@mkbhd", "limit": 50}
    assert identity_config("youtube", config) == {"url": "https://www.youtube.com/@mkbhd"}


def test_identity_config_keeps_only_the_feed_for_google_news() -> None:
    """A Google News source is its topic or search; the edition and the
    headline count are settings, so changing them keeps the source (ADR-0078)."""
    config = {"feed": "search:climate change", "edition": "GB:en", "limit": 40}
    assert identity_config("google_news", config) == {"feed": "search:climate change"}
    assert config_hash(identity_config("google_news", config)) == config_hash(
        identity_config("google_news", {"feed": "search:climate change"})
    )


def test_identity_config_refuses_a_plugin_with_no_rule() -> None:

    with pytest.raises(ValueError):
        identity_config("some_plugin", {"handle": "@someone"})


def test_identity_config_refuses_a_config_missing_its_identity_key() -> None:
    """A rule keyed by the plugin, not by whichever keys happen to be present."""

    with pytest.raises(ValueError):
        identity_config("all_events", {"window": "all"})


def test_differing_extraction_settings_do_not_change_identity() -> None:
    """The whole point of docs/plugins.md: editing a setting must never look
    like a different source to the `(user_id, plugin_id, config_hash)` dedup
    index."""
    base = {"url": "https://a.example/feed"}
    full = {**base, "full_text": True, "include_images": True}
    summary_only = {**base, "full_text": False, "include_images": False}
    assert config_hash(identity_config("rss", full)) == config_hash(
        identity_config("rss", summary_only)
    )
    assert config_hash(identity_config("rss", full)) == config_hash(identity_config("rss", base))
