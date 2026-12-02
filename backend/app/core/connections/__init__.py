"""Connected accounts: the pure rules (ADR-0118).

A user connects an outside account (Spotify) by signing in on the provider's
own page. This module holds what needs no database and no network: the
provider's addresses and scopes, the one-time `state` and PKCE values, the
authorize URL, and the check on where to send the user afterwards.

Nothing here logs, and nothing here holds a token.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
from dataclasses import dataclass
from urllib.parse import urlencode

from app.core.errors import AppError

SPOTIFY = "spotify"
PROVIDERS = (SPOTIFY,)

# Read-only, and as few as the sources need: the artists a user follows and the
# shows they have saved. Never a write scope.
SPOTIFY_SCOPES = ("user-follow-read", "user-library-read")

SPOTIFY_AUTHORIZE_URL = "https://accounts.spotify.com/authorize"
SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"  # noqa: S105 - an address
SPOTIFY_ME_URL = "https://api.spotify.com/v1/me"

# A started sign-in is good for this long, and for one use.
STATE_TTL_SECONDS = 600
# An access token this close to expiring is refreshed before it is handed out.
REFRESH_MARGIN_SECONDS = 60

DEFAULT_RETURN_TO = "/sources"


class UnknownProviderError(AppError):
    """No such provider."""

    code = "not_found"
    http_status = 404


class ProviderNotConfiguredError(AppError):
    """The instance has not set the provider's credentials, so Connect is not offered."""

    code = "provider_not_configured"
    http_status = 404


class InvalidStateError(AppError):
    """The sign-in's `state` is unknown, expired, used, or another user's."""

    code = "invalid_state"
    http_status = 400


class ProviderRefusedError(AppError):
    """The provider reported an error, or the user declined to connect."""

    code = "connection_refused"
    http_status = 400


class ProviderUnavailableError(AppError):
    """The provider's account service could not be reached, or answered nonsense."""

    code = "provider_unavailable"
    http_status = 502


class NeedsReconnectError(AppError):
    """The provider no longer honours this connection: the user must connect again."""

    code = "needs_reconnect"
    http_status = 409


@dataclass(frozen=True)
class ProviderApp:
    """The instance's registered app at a provider (its client ID and secret) and
    where the provider sends the browser back to. Built from settings by the API;
    the secret is never logged or returned."""

    client_id: str
    client_secret: str
    redirect_uri: str

    def __repr__(self) -> str:  # never print the secret, even by accident
        return f"ProviderApp(client_id={self.client_id!r}, redirect_uri={self.redirect_uri!r})"


def ensure_provider(provider: str) -> str:
    """The provider name, or `UnknownProviderError`."""
    if provider not in PROVIDERS:
        raise UnknownProviderError(f"unknown provider: {provider}")
    return provider


def new_state() -> str:
    """An unguessable one-time value that ties the callback to the sign-in that began it."""
    return secrets.token_urlsafe(32)


def hash_state(state: str) -> str:
    """What is stored for a `state`. The value itself is never kept."""
    return hashlib.sha256(state.encode()).hexdigest()


@dataclass(frozen=True)
class Pkce:
    verifier: str
    challenge: str


def new_pkce() -> Pkce:
    """A PKCE pair (RFC 7636, method S256): the challenge goes to the provider
    now, the verifier when the code is exchanged, so a stolen code is useless."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode()).digest()
    return Pkce(verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode())


def spotify_authorize_url(*, client_id: str, redirect_uri: str, state: str, challenge: str) -> str:
    """The Spotify page the browser is sent to."""
    query = urlencode(
        {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": " ".join(SPOTIFY_SCOPES),
            "state": state,
            "code_challenge_method": "S256",
            "code_challenge": challenge,
        }
    )
    return f"{SPOTIFY_AUTHORIZE_URL}?{query}"


def safe_return_to(value: str | None) -> str:
    """Where to send the user after connecting: a path on this site, never another.

    Anything else (an absolute URL, `//host`, a backslash trick) falls back to
    the sources page, so a crafted link cannot turn the callback into an open
    redirect.
    """
    if not value or not value.startswith("/") or value.startswith("//") or "\\" in value:
        return DEFAULT_RETURN_TO
    if any(ord(char) < 32 for char in value):
        return DEFAULT_RETURN_TO
    return value
