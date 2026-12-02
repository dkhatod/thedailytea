"""Connected accounts: sign in, store, refresh, disconnect (ADR-0118).

A user connects an outside account (Spotify) by signing in on the provider's
own page. This module runs both halves of that, and hands the worker a valid
access token when a source needs one.

**The API still never fetches content (ADR-0009).** The two calls made here are
to the provider's *account* service, with the instance's client secret, which a
browser must not hold: swap a code for tokens, and read who signed in. They go
through the shared fetch layer and its guard.

**Tokens are secrets (ADR-0014).** They are encrypted with `SECRETS_KEY` before
they reach the repository, never logged, and never returned to a caller except
`access_token`, which is for the plugin that declared it, for one fetch.
"""

from __future__ import annotations

import base64
import datetime as dt
import logging
import uuid
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.core.connections import (
    REFRESH_MARGIN_SECONDS,
    SPOTIFY,
    SPOTIFY_ME_URL,
    SPOTIFY_TOKEN_URL,
    STATE_TTL_SECONDS,
    InvalidStateError,
    NeedsReconnectError,
    ProviderApp,
    ProviderRefusedError,
    ProviderUnavailableError,
    ensure_provider,
    hash_state,
    new_pkce,
    new_state,
    safe_return_to,
    spotify_authorize_url,
)
from app.core.source_secrets import decrypt_secrets, encrypt_secrets
from app.core.sources.settings import InvalidConfigError
from app.repositories.connections import Connection as Connection
from app.repositories.connections import ConnectionRepository

logger = logging.getLogger("app.connections")


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


async def list_connections(session: AsyncSession, *, user_id: uuid.UUID) -> list[Connection]:
    return await ConnectionRepository(session, user_id=user_id).list()


async def start_sign_in(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    provider: str,
    app: ProviderApp,
    secrets_key: str,
    return_to: str | None = None,
    now: dt.datetime | None = None,
) -> str:
    """Begin a sign-in: remember it, and return the provider page to send the browser to.

    The caller commits. `return_to` is reduced to a path on this site.
    """
    ensure_provider(provider)
    now = now or _now()
    state = new_state()
    pkce = new_pkce()
    await ConnectionRepository(session, user_id=user_id).create_state(
        provider=provider,
        state_hash=hash_state(state),
        code_verifier_encrypted=encrypt_secrets({"verifier": pkce.verifier}, key=secrets_key)
        or b"",
        return_to=safe_return_to(return_to),
        expires_at=now + dt.timedelta(seconds=STATE_TTL_SECONDS),
    )
    return spotify_authorize_url(
        client_id=app.client_id,
        redirect_uri=app.redirect_uri,
        state=state,
        challenge=pkce.challenge,
    )


async def complete_sign_in(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    provider: str,
    app: ProviderApp,
    secrets_key: str,
    http: httpx.AsyncClient,
    code: str | None,
    state: str,
    error: str | None = None,
    now: dt.datetime | None = None,
) -> tuple[Connection, str]:
    """Finish a sign-in from the provider's redirect. Returns the connection and
    where to send the user next. The caller commits.

    Refuses when the provider reported an error (the user pressed Cancel), when
    the `state` is not an unused, unexpired one **this user** began, or when the
    provider will not hand over tokens.
    """
    ensure_provider(provider)
    now = now or _now()
    repo = ConnectionRepository(session, user_id=user_id)
    if error:
        # Spend the state so the abandoned sign-in cannot be replayed.
        await repo.consume_state(provider=provider, state_hash=hash_state(state), now=now)
        await session.commit()
        raise ProviderRefusedError(f"the provider reported: {error}")
    stored = await repo.consume_state(provider=provider, state_hash=hash_state(state), now=now)
    if stored is None or not code:
        raise InvalidStateError("the sign-in state is not valid")

    verifier = decrypt_secrets(stored.code_verifier_encrypted, key=secrets_key).get("verifier", "")
    try:
        tokens = await _token_request(
            http,
            app,
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": app.redirect_uri,
                "code_verifier": verifier,
            },
        )
    except NeedsReconnectError as exc:
        # A code the provider will not accept (used, expired, or the PKCE check
        # failed) is a failed sign-in, not a connection that went bad.
        raise ProviderRefusedError("the provider did not accept the sign-in") from exc
    access = _text(tokens, "access_token")
    refresh = _text(tokens, "refresh_token")
    if not refresh:
        raise ProviderUnavailableError("the provider gave no refresh token")
    account_id, display_name = await _whoami(http, access)

    connection = await repo.upsert(
        provider=provider,
        external_account_id=account_id,
        display_name=display_name,
        scopes=_text(tokens, "scope").split(),
        refresh_token_encrypted=encrypt_secrets({"token": refresh}, key=secrets_key),
        access_token_encrypted=encrypt_secrets({"token": access}, key=secrets_key),
        access_expires_at=now + dt.timedelta(seconds=_expires_in(tokens)),
    )
    return connection, safe_return_to(stored.return_to)


async def access_token(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    connection_id: uuid.UUID,
    app: ProviderApp,
    secrets_key: str,
    http: httpx.AsyncClient,
    now: dt.datetime | None = None,
    force_refresh: bool = False,
) -> str:
    """A valid access token for this user's connection, refreshed if it is about to expire.

    The row is locked while this runs, so two fetches that both find the token
    expired refresh it once: the second waits, then reads the new one. This
    **commits** before it returns, to release that lock before the caller goes
    on to a long fetch.

    `force_refresh` skips the expiry check once, for a provider that refused a
    stored token it still thinks is good. It takes the same locked refresh path.

    When the provider no longer honours the refresh token (the user revoked
    access, or it was rotated away), the tokens are cleared, the connection is
    marked `needs_reconnect`, and `NeedsReconnectError` is raised.
    """
    now = now or _now()
    repo = ConnectionRepository(session, user_id=user_id)
    stored = await repo.tokens_for_update(connection_id)
    if stored.connection.status != "connected" or stored.refresh_token_encrypted is None:
        await session.commit()
        raise NeedsReconnectError("this connection needs to be connected again")

    margin = dt.timedelta(seconds=REFRESH_MARGIN_SECONDS)
    if (
        not force_refresh
        and stored.access_token_encrypted is not None
        and stored.access_expires_at is not None
        and stored.access_expires_at > now + margin
    ):
        token = decrypt_secrets(stored.access_token_encrypted, key=secrets_key).get("token", "")
        await session.commit()
        return token

    refresh = decrypt_secrets(stored.refresh_token_encrypted, key=secrets_key).get("token", "")
    try:
        tokens = await _token_request(
            http, app, {"grant_type": "refresh_token", "refresh_token": refresh}
        )
    except NeedsReconnectError:
        await repo.clear_tokens(connection_id)
        await session.commit()
        raise
    except ProviderUnavailableError:
        await session.rollback()  # nothing changed; release the lock
        raise
    access = _text(tokens, "access_token")
    rotated = tokens.get("refresh_token")
    await repo.update_tokens(
        connection_id,
        access_token_encrypted=encrypt_secrets({"token": access}, key=secrets_key) or b"",
        access_expires_at=now + dt.timedelta(seconds=_expires_in(tokens)),
        refresh_token_encrypted=(
            encrypt_secrets({"token": rotated}, key=secrets_key)
            if isinstance(rotated, str) and rotated
            else None
        ),
    )
    await session.commit()
    return access


async def disconnect(
    session: AsyncSession, *, user_id: uuid.UUID, connection_id: uuid.UUID
) -> Connection:
    """Forget the stored tokens. The connection stays, marked as needing a reconnect,
    so the sources that point at it show "Reconnect" and come back if the same
    account is connected again. The caller commits."""
    return await ConnectionRepository(session, user_id=user_id).clear_tokens(connection_id)


# --- the provider's account service ---------------------------------------------


async def _token_request(
    http: httpx.AsyncClient, app: ProviderApp, form: dict[str, str]
) -> dict[str, Any]:
    """POST to the provider's token endpoint, authenticated as the instance's app."""
    basic = base64.b64encode(f"{app.client_id}:{app.client_secret}".encode()).decode()
    try:
        response = await http.post(
            SPOTIFY_TOKEN_URL,
            data=form,
            headers={"Authorization": f"Basic {basic}", "Accept": "application/json"},
        )
    except httpx.HTTPError as exc:
        logger.warning("token endpoint unreachable: %s", type(exc).__name__)
        raise ProviderUnavailableError("the provider could not be reached") from exc
    body = _json(response)
    if response.status_code == 200:
        return body
    reason = str(body.get("error", ""))
    if response.status_code == 400 and reason == "invalid_grant":
        raise NeedsReconnectError("the provider no longer honours this connection")
    logger.warning("token endpoint answered %s %s", response.status_code, reason or "-")
    raise ProviderUnavailableError("the provider refused the request")


async def _whoami(http: httpx.AsyncClient, access: str) -> tuple[str, str]:
    """Who signed in: the provider's account id and display name."""
    try:
        response = await http.get(SPOTIFY_ME_URL, headers={"Authorization": f"Bearer {access}"})
    except httpx.HTTPError as exc:
        raise ProviderUnavailableError("the provider could not be reached") from exc
    body = _json(response)
    account_id = body.get("id")
    if response.status_code != 200 or not isinstance(account_id, str) or not account_id:
        raise ProviderUnavailableError("the provider did not say who signed in")
    name = body.get("display_name")
    return account_id, name if isinstance(name, str) and name else account_id


def _json(response: httpx.Response) -> dict[str, Any]:
    try:
        body = response.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


def _text(body: dict[str, Any], key: str) -> str:
    value = body.get(key)
    return value if isinstance(value, str) else ""


def _expires_in(body: dict[str, Any]) -> int:
    value = body.get("expires_in")
    return value if isinstance(value, int) and value > 0 else 3600


__all__ = [
    "SPOTIFY",
    "Connection",
    "access_token",
    "complete_sign_in",
    "disconnect",
    "list_connections",
    "start_sign_in",
]


def provider_apps(settings: Settings) -> dict[str, ProviderApp]:
    """The outside-account apps this instance has set up, by provider.

    Empty when none is. The API's Connect routes and the worker's token step
    both read their credentials from here, so they cannot disagree.
    """
    apps: dict[str, ProviderApp] = {}
    if settings.spotify_configured:
        secret = settings.spotify_client_secret
        apps[SPOTIFY] = ProviderApp(
            client_id=settings.spotify_client_id or "",
            client_secret=secret.get_secret_value() if secret else "",
            redirect_uri=settings.connection_redirect_uri(SPOTIFY),
        )
    return apps


async def require_own_connection(
    session: AsyncSession, *, user_id: uuid.UUID, provider: str, config: dict[str, Any]
) -> None:
    """A source that reads a connected account must point at the **adder's own** one.

    The lookup goes through the user-scoped repository, so someone else's
    connection is a 404, the same as for any record that is not theirs. The
    connection's provider must be the one the plugin signs in with.
    """
    try:
        connection_id = uuid.UUID(str(config.get("connection_id")))
    except ValueError:
        raise InvalidConfigError([{"field": "connection_id", "code": "invalid"}]) from None
    connection = await ConnectionRepository(session, user_id=user_id).get(connection_id)
    if connection.provider != provider:
        raise InvalidConfigError([{"field": "connection_id", "code": "invalid"}])
