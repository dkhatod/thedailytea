"""Substack handle, profile and publication URL detection (SDK-only)."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from app.plugins.sdk import UrlMatch

from .archive import PROFILE_PREFIX

_HANDLE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
_PROFILE = re.compile(r"^[a-z0-9_][a-z0-9_-]{0,62}$")
_HOST = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")


def _profile_match(handle: str) -> UrlMatch | None:
    lowered = handle.lower()
    if not _PROFILE.match(lowered):
        return None
    return UrlMatch(
        config={"url": f"{PROFILE_PREFIX}{lowered}"},
        source_name=lowered[:100],
        canonical_url=None,
    )


def match_url(value: str) -> UrlMatch | None:
    """A Substack handle, publication host or profile address as its feed identity."""
    raw = value.strip()
    if not raw:
        return None
    if raw.startswith("@"):
        raw = raw[1:]
        lowered = raw.lower()
        if _HANDLE.match(lowered):
            feed = f"https://{lowered}.substack.com/feed"
            return UrlMatch(config={"url": feed}, source_name=lowered[:100], canonical_url=feed)
        return _profile_match(raw)
    lowered = raw.lower()
    if _HANDLE.match(lowered):
        feed = f"https://{lowered}.substack.com/feed"
        return UrlMatch(config={"url": feed}, source_name=lowered[:100], canonical_url=feed)
    try:
        parts = urlsplit(lowered if "://" in lowered else f"https://{lowered}")
    except ValueError:
        return None
    if parts.scheme not in ("http", "https"):
        return None
    host = parts.hostname or ""
    if not _HOST.match(host) or parts.username or parts.password:
        return None
    path = [segment for segment in parts.path.split("/") if segment]
    if host in ("substack.com", "www.substack.com"):
        first = path[0] if path else ""
        return _profile_match(first[1:]) if first.startswith("@") else None
    if host == "open.substack.com":
        if len(path) >= 2 and path[0] == "pub" and _HANDLE.match(path[1]):
            feed = f"https://{path[1]}.substack.com/feed"
            return UrlMatch(config={"url": feed}, source_name=path[1], canonical_url=feed)
        return None
    if host.endswith(".substack.com"):
        label = host.removesuffix(".substack.com").removeprefix("www.")
        if not _HANDLE.match(label):
            return None
        feed = f"https://{label}.substack.com/feed"
        return UrlMatch(config={"url": feed}, source_name=label, canonical_url=feed)
    if len(path) >= 2 and path[0] == "p":
        label = host.removeprefix("www.").split(".")[0]
        feed = f"https://{host.removeprefix('www.')}/feed"
        return UrlMatch(config={"url": feed}, source_name=label[:100], canonical_url=feed)
    return None
