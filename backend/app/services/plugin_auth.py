"""Sign a plugin in with its source's connected account, for one fetch (docs/plugins.md).

`run_ingest` calls this before the run row is written, for a plugin whose
manifest has an `[auth] provider`. It is its own module because it is its own
job: the ingest pipeline fetches and stores; this turns a source's
`connection_id` into a token the plugin may use once, or into the typed failure
that explains why it cannot.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Mapping
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.connections import NeedsReconnectError, ProviderApp, ProviderUnavailableError
from app.core.source_secrets import SecretsUnreadableError
from app.fetch.client import provider_api_http
from app.plugins.host import LoadedPlugin
from app.repositories.errors import NotFoundError
from app.services.connections import access_token
from thedailytea_sdk.sdk import REFUSED_401_DETAIL, TypedFailure


async def with_access_token(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    provider: str,
    config: dict[str, Any],
    http: httpx.AsyncClient,
    secrets_key: str | None,
    provider_apps: Mapping[str, ProviderApp] | None,
    now: dt.datetime,
    force_refresh: bool = False,
) -> dict[str, Any] | TypedFailure:
    """The config plus a fresh `access_token` for the source's connected account.

    The source's `connection_id` is looked up **through its owner**, so a source
    can never borrow someone else's account. The token lives in this call's
    config only: it is not stored, and the plugin never sees the refresh token
    or the app's secret (docs/plugins.md). A connection that needs signing in
    again is `auth_required`; the provider being down is `unreachable`.
    `force_refresh` makes one retry take the refresh path even when the stored
    token has not expired.
    """
    raw = config.get("connection_id")
    try:
        connection_id = uuid.UUID(str(raw))
    except ValueError:
        return TypedFailure("auth_required", "no connected account")
    app = (provider_apps or {}).get(provider)
    if app is None or secrets_key is None:
        return TypedFailure("auth_required", f"{provider} is not set up on this instance")
    async with provider_api_http(http) as api_http:
        try:
            token = await access_token(
                session,
                user_id=user_id,
                connection_id=connection_id,
                app=app,
                secrets_key=secrets_key,
                http=api_http,
                now=now,
                force_refresh=force_refresh,
            )
        except NeedsReconnectError:
            return TypedFailure("auth_required", f"reconnect {provider}")
        except NotFoundError:
            return TypedFailure("auth_required", "no connected account")
        except ProviderUnavailableError:
            return TypedFailure("unreachable", f"{provider} account service unavailable")
        except SecretsUnreadableError:
            return TypedFailure("auth_required", "connection tokens unreadable")
    return {**config, "access_token": token}


def is_token_refused(failure: object) -> bool:
    """Whether a provider refused the token with a 401 worth one refresh.

    The detail comes from the plugin through the SDK's shared constant. A 403
    allowlist refusal, a missing token and a rejected refresh are not this case.
    """
    return (
        isinstance(failure, TypedFailure)
        and failure.kind == "auth_required"
        and failure.detail == REFUSED_401_DETAIL
    )


async def prepare_for_plugin(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    plugin: LoadedPlugin | None,
    config: dict[str, Any] | TypedFailure,
    http: httpx.AsyncClient,
    secrets_key: str | None,
    provider_apps: Mapping[str, ProviderApp] | None,
    now: dt.datetime,
) -> tuple[str | None, dict[str, Any] | TypedFailure]:
    """The provider a plugin declares, and its config with a fresh token if needed.

    `run_ingest` calls this before it writes the run row: getting a token
    commits, or rolls back, its own transaction.
    """
    provider = plugin.manifest.auth_provider if plugin is not None else None
    if provider and not isinstance(config, TypedFailure):
        return provider, await with_access_token(
            session,
            user_id=user_id,
            provider=provider,
            config=config,
            http=http,
            secrets_key=secrets_key,
            provider_apps=provider_apps,
            now=now,
        )
    return provider, config
