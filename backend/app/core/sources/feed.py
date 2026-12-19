"""Turn a pasted feed link into an RSS source config.

Any `http(s)` link to an RSS or Atom feed. Whether it is a feed, and whether
the host is allowed, is checked when it is fetched (the fetch layer guards
private addresses); this only rejects what cannot be a public web link.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit

from app.core.sources import InvalidSourceError, ensure_supported_host
from app.core.sources.substack import HOST_RE, alias_from


@dataclass(frozen=True)
class FeedSource:
    """A normalized feed follow: the feed URL, a default alias, a display name."""

    feed_url: str
    alias: str
    name: str


def normalize_feed(raw: str) -> FeedSource:
    """Normalize a pasted feed link. Raises `InvalidSourceError` for anything else."""
    value = raw.strip()
    if not value:
        raise InvalidSourceError("paste a link to an RSS or Atom feed")
    # A NUL in the path or query survives URL parsing and would be stored in
    # the source config (jsonb), which cannot hold one — refused here with
    # the same answer as a host that does not parse, never stored.
    if "\x00" in value:
        raise InvalidSourceError("that does not look like a feed link")
    url = value if "://" in value else f"https://{value}"
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise InvalidSourceError("only http and https links are supported")
    try:
        port = parts.port
    except ValueError as exc:
        raise InvalidSourceError("that does not look like a feed link") from exc
    if parts.username or parts.password or port:
        raise InvalidSourceError("the link must not carry credentials or a port")
    host = (parts.hostname or "").lower()
    if not HOST_RE.match(host):
        raise InvalidSourceError("that does not look like a feed link")
    ensure_supported_host(host.removeprefix("www."), path_and_query=f"{parts.path}?{parts.query}")
    label = host.removeprefix("www.").split(".")[0]
    clean = parts._replace(netloc=host, fragment="").geturl()
    return FeedSource(feed_url=clean, alias=alias_from(label), name=label)
