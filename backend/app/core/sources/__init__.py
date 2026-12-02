"""Source configuration rules (docs/plugins.md §4).

Pure functions: no database, no network. Services call these before writing.
"""

from __future__ import annotations

from app.core.errors import AppError
from app.core.sources.identity import (
    IDENTITY_KEYS as IDENTITY_KEYS,
)
from app.core.sources.identity import (
    config_hash as config_hash,
)
from app.core.sources.identity import (
    identity_config as identity_config,
)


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
