"""Canonical URLs for duplicate and seen checks (docs/composition.md §2 steps 3-4).

Ingest stores the canonical URL on each item version; the composer compares
it. The transform is versioned: `item_versions.canonical_url_version` records
which version produced a stored value, so a later, smarter transform can be
told apart from this one. Bump `CANONICAL_URL_VERSION` whenever the output for
any input changes.
"""

from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

CANONICAL_URL_VERSION = 1

# Query parameters that only track the click, never change the page.
_TRACKING_PREFIXES = ("utm_",)
_TRACKING_PARAMS = frozenset({"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "r", "s"})


def canonical_url(url: str | None) -> str | None:
    """Version 1: lowercase scheme and host, drop fragment and tracking params,
    drop a trailing slash and default ports. `None` for no URL or a non-web URL.
    """
    if not url:
        return None
    try:
        parts = urlsplit(url.strip())
        port = parts.port
    except ValueError:
        return None
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https") or not parts.hostname:
        return None
    host = parts.hostname.lower()
    if port is not None and not (
        (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    ):
        host = f"{host}:{port}"
    query = urlencode(
        [
            (key, value)
            for key, value in parse_qsl(parts.query, keep_blank_values=True)
            if key.lower() not in _TRACKING_PARAMS
            and not key.lower().startswith(_TRACKING_PREFIXES)
        ]
    )
    path = parts.path.rstrip("/")
    return urlunsplit((scheme, host, path, query, ""))
