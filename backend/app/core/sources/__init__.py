"""Source configuration rules (docs/plugins.md §4).

Pure functions: no database, no network. Services call these before writing.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from app.core.errors import AppError


class InvalidSourceError(AppError):
    """The user-supplied source could not be turned into a valid config."""

    code = "invalid_source"
    http_status = 422


class NoPluginError(AppError):
    """A link to a platform no plugin handles yet (YouTube, Spotify, ...)."""

    code = "no_plugin"
    http_status = 422


# Common sites a pasted link is never a readable feed for: no plugin handles them
# yet, or they serve pages and apps, not feeds. A link to one is refused on the
# spot, with no fetch, so only links that might work are ever checked. The sources
# page keeps the same list (`lib/paper/sources.ts`) to name the site up front.
UNSUPPORTED_HOSTS = (
    # video and audio platforms, until their plugins exist. YouTube has one
    # (`youtube`, ADR-0046), reached through `POST /v1/sources/plugin`; it stays
    # here because the feed and Substack adds must still refuse it (an `rss`
    # source of a YouTube feed prints nothing: the feed has no article text).
    "youtube.com",
    "youtu.be",
    "spotify.com",
    "vimeo.com",
    "twitch.tv",
    "netflix.com",
    # social networks and messengers
    "facebook.com",
    "fb.com",
    "fb.me",
    "instagram.com",
    "twitter.com",
    "x.com",
    "threads.net",
    "tiktok.com",
    "linkedin.com",
    "pinterest.com",
    "snapchat.com",
    "whatsapp.com",
    "discord.com",
    "discord.gg",
    "t.me",
    "telegram.org",
    # shops and search
    "amazon.com",
    "ebay.com",
    "google.com",
)

# The few blocked sites that do serve feeds at an address of their own (a YouTube
# channel's `videos.xml`, a Google News `/rss`). Elsewhere on the list there is no
# feed to find, so nothing is let through there.
SOME_FEEDS = ("youtube.com", "vimeo.com", "google.com")

_FEED_MARKERS = ("/feed", "/rss", "/atom", "videos.xml", "format=rss", "format=atom")
_FEED_SUFFIXES = (".rss", ".xml", ".atom")


def looks_like_feed_address(path_and_query: str) -> bool:
    """Whether an address reads like a feed's own address, not a web page."""
    value = path_and_query.lower()
    path = value.split("?", 1)[0]
    return path.endswith(_FEED_SUFFIXES) or any(marker in value for marker in _FEED_MARKERS)


def ensure_supported_host(host: str, *, path_and_query: str = "") -> None:
    """Raise `NoPluginError` for a link no plugin can use, without fetching it.

    `host` (or a subdomain of it) is on the unsupported list. The one exception:
    a site in `SOME_FEEDS` with an address that looks like a feed's own address
    is still tried.
    """
    host = host.lower()

    def on(names: tuple[str, ...]) -> bool:
        return any(host == name or host.endswith(f".{name}") for name in names)

    if on(UNSUPPORTED_HOSTS) and not (on(SOME_FEEDS) and looks_like_feed_address(path_and_query)):
        raise NoPluginError(f"No plugin found for {host}.")


def config_hash(config: dict[str, Any]) -> str:
    """Stable hash of a source config, for the `(user_id, plugin_id, config_hash)` index.

    Canonical JSON (sorted keys, no whitespace), the same shape as
    `app.composition.versions.content_hash`, so key order never makes two
    follows of the same feed look different.

    **Always call this with `identity_config(config)`, never the whole
    config.** `config_hash` only answers "same row or a new one"; it must
    never see a field a user can edit later (docs/adr/0013).
    """
    canonical = json.dumps(config, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


# Which config keys identify a source, per plugin. Explicit, keyed by the
# plugin: a rule inferred from "whatever keys happen to be present" silently
# picks a field when a plugin renames one (docs/adr/0013).
IDENTITY_KEYS: Mapping[str, tuple[str, ...]] = {
    "rss": ("url",),
    # Same key as RSS, so a source moved from `rss` keeps its config_hash (ADR-0043).
    "substack": ("url",),
    "all_events": ("city",),
    # One source per AniList user; which parts it prints are settings (ADR-0045).
    "anilist": ("username",),
    # One source per channel/playlist address; the API key is a secret, not identity (ADR-0046).
    "youtube": ("url",),
    # One source per topic or search; the edition is a setting (ADR-0078).
    "google_news": ("feed",),
    # A recipe's identity is the page and its item selector: two different
    # lists on one page can be two sources (ADR-0069).
    "web_recipe": ("url", "items"),
    # One source per connected Spotify account; its parts are settings (ADR-0111).
    "spotify": ("connection_id",),
}


def identity_config(plugin_id: str, config: dict[str, Any]) -> dict[str, Any]:
    """The subset of `config` that identifies *which source this is* — the only
    part that should ever feed `config_hash` (docs/adr/0013).

    Everything else in `config` is a setting: a user can change it (e.g. the
    RSS extraction toggles, an events window) without that being "a different
    source" — a changed `config_hash` would fork the item pool under the
    `(user_id, plugin_id, config_hash)` dedup index, losing that source's
    history.

    The rule is per plugin and explicit (`IDENTITY_KEYS`): RSS's identity is
    its URL; AllEvents' is its city (one source per city). A plugin with no
    rule is a programming error, not a silent hash of whatever the caller sent.
    """
    keys = IDENTITY_KEYS.get(plugin_id)
    if keys is None:
        raise ValueError(f"no identity rule for plugin {plugin_id!r}")
    missing = [key for key in keys if key not in config]
    if missing:
        raise ValueError(f"plugin {plugin_id!r} identity needs {missing!r}")
    return {key: config[key] for key in keys}
