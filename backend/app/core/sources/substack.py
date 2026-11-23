"""Turn what a user types for a Substack into an RSS source config.

A Substack publication is an RSS feed at `https://<host>/feed`, so a Substack
creator is a plain `rss` source (docs/plugins.md §4: declarative sources are
config for first-party plugins). No Substack-specific plugin exists.

Accepted input:

- a handle: `astralcodexten`, `@astralcodexten`
- a host: `astralcodexten.substack.com`
- a URL: `https://astralcodexten.substack.com/p/some-post`, or a custom domain
  such as `https://www.slowboring.com`
- a profile link: `substack.com/@astralcodexten` (the address a publication's
  page shows today; the handle names the publication)

The result is always the publication root plus `/feed`; a post or profile path
is dropped.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from app.core.sources import InvalidSourceError, ensure_supported_host

_HANDLE_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
# Substack's own host serves profiles and its app, never a publication's feed.
# A profile address is `substack.com/@<handle>`, optionally with a path after it.
_APEX = "substack.com"
_PROFILE_PATH = re.compile(r"^/@([a-z0-9][a-z0-9-]{0,62})(?:/|$)")
# A DNS host name: labels of letters, digits and hyphens, at least one dot.
HOST_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
_ALIAS_MAX = 32
_SUBSTACK_SUFFIX = ".substack.com"


@dataclass(frozen=True)
class SubstackSource:
    """Normalized Substack follow: feed URL, a default alias, a display name."""

    feed_url: str
    alias: str
    name: str


def alias_from(label: str) -> str:
    """A `profile_sources.alias`: `^[a-z0-9][a-z0-9-]{0,31}$`."""
    alias = re.sub(r"[^a-z0-9-]+", "-", label.lower()).strip("-")
    alias = alias[:_ALIAS_MAX].rstrip("-")
    return alias or "substack"


def normalize_substack(raw: str) -> SubstackSource:
    """Normalize a handle, host or URL into a feed URL, alias and name.

    Raises `InvalidSourceError` for anything that is not plausibly a Substack
    publication or a public web host. Network checks (SSRF, reachability)
    happen later, in the fetch layer.
    """
    value = raw.strip()
    if not value:
        raise InvalidSourceError("enter a Substack handle or URL")
    if value.startswith("@"):
        value = value[1:]

    lowered = value.lower()
    if _HANDLE_RE.match(lowered):
        host = f"{lowered}{_SUBSTACK_SUFFIX}"
    else:
        url = lowered if "://" in lowered else f"https://{lowered}"
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https"):
            raise InvalidSourceError("only http and https URLs are supported")
        try:
            port = parts.port
        except ValueError as exc:
            raise InvalidSourceError("that does not look like a Substack handle or URL") from exc
        if parts.username or parts.password or port:
            raise InvalidSourceError("the URL must not carry credentials or a port")
        host = parts.hostname or ""
        if not HOST_RE.match(host):
            raise InvalidSourceError("that does not look like a Substack handle or URL")
        # `substack.com/@handle` is the address a publication's own page shows,
        # and it serves no feed: Substack answers 404 to `@handle/feed` and
        # redirects the profile page to its app (checked 2026-11-23). Storing it
        # as a feed made every such follow fail `not_found` forever, so the
        # profile path is read for the handle instead (TASK-DK0462).
        if host.removeprefix("www.") == _APEX:
            profile = _PROFILE_PATH.match(parts.path.lower())
            if profile is None:
                raise InvalidSourceError(
                    "use the publication's address, such as astralcodexten.substack.com"
                )
            host = f"{profile.group(1)}{_SUBSTACK_SUFFIX}"

    ensure_supported_host(host.removeprefix("www."))
    if host.endswith(_SUBSTACK_SUFFIX):
        label = host[: -len(_SUBSTACK_SUFFIX)]
        if label.startswith("www."):
            label = label[4:]
        if not label or not _HANDLE_RE.match(label):
            raise InvalidSourceError("that does not look like a Substack handle or URL")
        host = f"{label}{_SUBSTACK_SUFFIX}"
    else:
        # Custom domain: the first label that is not `www` names it.
        label = host.removeprefix("www.").split(".")[0]

    return SubstackSource(
        feed_url=f"https://{host}/feed",
        alias=alias_from(label),
        name=label,
    )
