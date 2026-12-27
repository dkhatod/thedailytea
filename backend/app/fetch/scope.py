"""Typed transport scope and host-owned provider API endpoint classification.

Content fetches obey robots.txt in safe mode. Declared provider API endpoints
are exempt from robots for both host provider calls and plugin ctx.http traffic,
while every other path on those hosts keeps the content guards.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit

TransportScope = Literal["content", "provider_api"]
CONTENT: TransportScope = "content"
PROVIDER_API: TransportScope = "provider_api"


@dataclass(frozen=True)
class ProviderApiEndpoint:
    host: str
    path_prefix: str

    def matches(self, url: str) -> bool:
        parts = urlsplit(url)
        if (parts.hostname or "").casefold() != self.host:
            return False
        if self.path_prefix.endswith("/"):
            return parts.path.startswith(self.path_prefix)
        return parts.path == self.path_prefix


PROVIDER_API_ENDPOINTS: tuple[ProviderApiEndpoint, ...] = (
    ProviderApiEndpoint("accounts.spotify.com", "/api/token"),
    ProviderApiEndpoint("api.spotify.com", "/v1/"),
    ProviderApiEndpoint("musicbrainz.org", "/ws/2/"),
    ProviderApiEndpoint("api.listenbrainz.org", "/1/explore/fresh-releases/"),
)


def is_provider_api(url: str) -> bool:
    return any(endpoint.matches(url) for endpoint in PROVIDER_API_ENDPOINTS)
