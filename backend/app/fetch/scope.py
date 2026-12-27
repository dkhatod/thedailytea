"""Typed transport scope and host-owned provider API endpoint classification.

Content fetches obey robots.txt in safe mode. Declared provider API endpoints
are exempt from robots for both host provider calls and plugin ctx.http traffic,
while every other path on those hosts keeps the content guards.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from urllib.parse import unquote, urlsplit

TransportScope = Literal["content", "provider_api"]
CONTENT: TransportScope = "content"
PROVIDER_API: TransportScope = "provider_api"

_HEX_DIGITS = frozenset("0123456789abcdefABCDEF")


def _canonical_path(raw: str) -> str | None:
    if not raw.startswith("/"):
        return None
    index = 0
    while index < len(raw):
        if raw[index] == "%":
            if (
                index + 2 >= len(raw)
                or raw[index + 1] not in _HEX_DIGITS
                or raw[index + 2] not in _HEX_DIGITS
            ):
                return None
            index += 3
        else:
            index += 1
    try:
        path = unquote(raw, errors="strict")
    except UnicodeDecodeError:
        return None
    if any(char in path for char in "\\?#%"):
        return None
    if any(ord(char) < 0x20 or ord(char) == 0x7F for char in path):
        return None
    if any(segment in (".", "..") for segment in path.split("/")):
        return None
    return path


@dataclass(frozen=True)
class ProviderApiEndpoint:
    host: str
    path_prefix: str

    def matches(self, url: str) -> bool:
        try:
            parts = urlsplit(url)
            port = parts.port
        except ValueError:
            return False
        if parts.scheme != "https" or port not in (None, 443):
            return False
        if (parts.hostname or "").casefold() != self.host:
            return False
        if parts.username is not None or parts.password is not None:
            return False
        if parts.netloc.casefold() not in (self.host, f"{self.host}:443"):
            return False
        path = _canonical_path(parts.path)
        if path is None:
            return False
        if self.path_prefix.endswith("/"):
            return path.startswith(self.path_prefix)
        return path == self.path_prefix


PROVIDER_API_ENDPOINTS: tuple[ProviderApiEndpoint, ...] = (
    ProviderApiEndpoint("accounts.spotify.com", "/api/token"),
    ProviderApiEndpoint("api.spotify.com", "/v1/"),
    ProviderApiEndpoint("musicbrainz.org", "/ws/2/"),
    ProviderApiEndpoint("api.listenbrainz.org", "/1/explore/fresh-releases/"),
)


def is_provider_api(url: str) -> bool:
    return any(endpoint.matches(url) for endpoint in PROVIDER_API_ENDPOINTS)
