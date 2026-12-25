"""Discovery URL validation with typed errors."""

from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit

from app.core.errors import AppError


class InvalidDiscoveryUrlError(AppError):
    code = "invalid_discovery_url"
    http_status = 422


def normalize_discovery_url(raw: str) -> str:
    value = raw.strip()
    if not value:
        raise InvalidDiscoveryUrlError("url is required")
    if "://" not in value:
        value = "https://" + value
    try:
        parts = urlsplit(value)
        hostname = parts.hostname
        port = parts.port
    except ValueError as exc:
        raise InvalidDiscoveryUrlError("url is not valid") from exc
    if parts.scheme not in ("http", "https") or not hostname:
        raise InvalidDiscoveryUrlError("url must be http(s)")
    if port is not None and not (0 < port <= 65535):
        raise InvalidDiscoveryUrlError("url is not valid")
    if parts.username or parts.password:
        raise InvalidDiscoveryUrlError("credentials in URLs are not accepted")
    return urlunsplit((parts.scheme, parts.netloc, parts.path or "/", parts.query, ""))
