"""Safe picture locators for manifests and stored edition renditions.

One owner for the credential-free locator rule so the manifest builder and the edition picture
store cannot disagree about what may be stated.
"""

from __future__ import annotations

from urllib.parse import parse_qsl, urlsplit

CREDENTIAL_QUERY_KEYS = frozenset(
    {
        "key",
        "apikey",
        "api_key",
        "sig",
        "auth",
        "authorization",
        "expires",
        "password",
        "passwd",
        "client_secret",
        "x-amz-signature",
        "x-amz-credential",
        "x-amz-security-token",
        "x-goog-signature",
        "x-goog-credential",
    }
)
CREDENTIAL_MARKERS = (
    "token",
    "secret",
    "signature",
    "credential",
    "password",
    "passwd",
)


def locator_origin(locator: str) -> tuple[str, str | None]:
    """The locator's origin and its credential-free form (None when it carries credentials)."""
    parsed = urlsplit(locator)
    try:
        port = parsed.port
    except ValueError:
        return "", None
    authority = ""
    if parsed.hostname:
        authority = parsed.hostname if port is None else f"{parsed.hostname}:{port}"
    origin = f"{parsed.scheme}://{authority}" if parsed.scheme and authority else ""
    if parsed.username is not None or parsed.password is not None:
        return origin, None
    for key, _value in parse_qsl(parsed.query, keep_blank_values=True):
        lowered = key.lower()
        if lowered in CREDENTIAL_QUERY_KEYS or any(
            marker in lowered for marker in CREDENTIAL_MARKERS
        ):
            return origin, None
    return origin, locator


__all__ = ["CREDENTIAL_MARKERS", "CREDENTIAL_QUERY_KEYS", "locator_origin"]
