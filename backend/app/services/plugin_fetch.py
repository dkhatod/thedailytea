"""Call a plugin's fetch, with one token refresh if the provider refuses it.

`run_ingest` owns the run row and the item store; this module owns the one
decision that happens between them: a plugin's `auth_required` with the shared
401 detail gets exactly one forced refresh and one retry of the same fetch.
Every other failure returns on the first attempt (docs/adr/0118 item 7).
"""

from __future__ import annotations

import asyncio
import datetime as dt
import uuid
from collections.abc import Mapping
from typing import Any

import httpx2 as httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.connections import ProviderApp
from app.fetch.render import RenderError
from app.fetch.scrape import ScrapeError
from app.plugins.host import LoadedPlugin
from app.plugins.sdk import TypedFailure
from app.services.plugin_auth import is_token_refused, with_access_token


async def call_plugin(
    plugin: LoadedPlugin, ctx: Any, config: dict[str, Any] | TypedFailure
) -> list[Any] | TypedFailure:
    """One plugin fetch, with its failures kept inside the typed envelope."""
    try:
        result = await asyncio.wait_for(
            plugin.module.fetch(ctx, config), timeout=plugin.manifest.timeout_s
        )
    except (TimeoutError, httpx.TimeoutException):
        return TypedFailure("timeout", "fetch timed out")
    except httpx.TransportError as exc:
        return TypedFailure("unreachable", type(exc).__name__)
    except (RenderError, ScrapeError) as exc:  # a fetch capability fails this source only (§6)
        return TypedFailure(exc.kind, exc.detail)
    except Exception as exc:  # fail small: a plugin crash is a typed failure
        return TypedFailure("plugin_crash", type(exc).__name__)
    if isinstance(result, TypedFailure):
        return result
    if not isinstance(result, list):
        return TypedFailure("schema_violation", "fetch returned neither items nor a failure")
    return result


async def fetch_with_auth_retry(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    provider: str | None,
    plugin: LoadedPlugin,
    ctx: Any,
    config: dict[str, Any] | TypedFailure,
    http: httpx.AsyncClient,
    secrets_key: str | None,
    provider_apps: Mapping[str, ProviderApp] | None,
    now: dt.datetime,
) -> list[Any] | TypedFailure:
    """Fetch through `ctx`, retrying once only for a refused token.

    The refresh commits in `with_access_token`; a failure to refresh becomes
    this run's typed failure. The plugin never sees the refresh or its secret.
    """
    if isinstance(config, TypedFailure):
        return config
    outcome = await call_plugin(plugin, ctx, config)
    if provider is not None and is_token_refused(outcome):
        refreshed = await with_access_token(
            session,
            user_id=user_id,
            provider=provider,
            config=config,
            http=http,
            secrets_key=secrets_key,
            provider_apps=provider_apps,
            now=now,
            force_refresh=True,
        )
        if isinstance(refreshed, TypedFailure):
            return refreshed
        return await call_plugin(plugin, ctx, refreshed)
    return outcome
