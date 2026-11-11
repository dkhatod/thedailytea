"""Turn what a user types for a Substack into an RSS source config.

A Substack publication is an RSS feed at `https://<host>/feed`, so a Substack
creator is a plain `rss` source (docs/plugins.md §4: declarative sources are
config for first-party plugins). No Substack-specific plugin exists.

Accepted input:

- a handle: `astralcodexten`, `@astralcodexten`
- a host: `astralcodexten.substack.com`
- a URL: `https://astralcodexten.substack.com/p/some-post`, or a custom domain
  such as `https://www.slowboring.com`
- a share link from the Substack app: `https://open.substack.com/pub/<name>/p/…`
- a writer's profile: `https://substack.com/@<name>` (ADR-0077)

The result is the publication root plus `/feed`; a post path is dropped. A
profile is the one exception: a writer's `@name` is not always their
publication's address (`@caseynewton` writes Platformer), and the API never
fetches (ADR-0009), so the profile link itself is stored and the `substack`
plugin asks Substack which publication it writes, on each fetch.

Any other page on `substack.com` itself (the app's `/home/post/p-…` links, the
reader) names no publication, so it is refused with what to paste instead.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from app.core.sources import InvalidSourceError, ensure_supported_host

_HANDLE_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
# A DNS host name: labels of letters, digits and hyphens, at least one dot.
HOST_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
_ALIAS_MAX = 32
_SUBSTACK_SUFFIX = ".substack.com"
# Substack's own site and its share-link host: neither is a publication.
_SUBSTACK_SITE = ("substack.com", "www.substack.com")
_SHARE_HOST = "open.substack.com"
# A profile handle: letters, digits, `_` and `-` (Substack lowercases them).
_PROFILE_RE = re.compile(r"^[a-z0-9_][a-z0-9_-]{0,62}$")
PROFILE_PREFIX = "https://substack.com/@"
NOT_A_PUBLICATION = (
    "that Substack link names no publication: paste the publication's own link, "
    "like name.substack.com, or the writer's profile, substack.com/@name"
)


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
    path: list[str] = []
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
        path = [segment for segment in parts.path.split("/") if segment]

    if host in _SUBSTACK_SITE:
        return _profile(path)
    if host == _SHARE_HOST:
        # `open.substack.com/pub/<name>/p/<post>`: the publication is in the path.
        if len(path) < 2 or path[0] != "pub" or not _HANDLE_RE.match(path[1]):
            raise InvalidSourceError(NOT_A_PUBLICATION)
        host = f"{path[1]}{_SUBSTACK_SUFFIX}"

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


def _profile(path: list[str]) -> SubstackSource:
    """A `substack.com/@name` profile, stored as itself (see the module docstring)."""
    first = path[0] if path else ""
    handle = first[1:] if first.startswith("@") else ""
    if not _PROFILE_RE.match(handle):
        raise InvalidSourceError(NOT_A_PUBLICATION)
    return SubstackSource(
        feed_url=f"{PROFILE_PREFIX}{handle}",
        alias=alias_from(handle),
        name=handle,
    )
