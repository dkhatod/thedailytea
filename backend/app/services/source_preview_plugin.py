"""Plugin dispatch, credential resolution and URL/name preview builders."""

from __future__ import annotations

import asyncio
import datetime as dt
import uuid
from collections.abc import Mapping
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.core.connections import ProviderApp
from app.core.source_secrets import SecretsUnreadableError, decrypt_secrets
from app.core.sources.identity import identity_keys
from app.core.sources.settings import secret_fields
from app.fetch.render import RenderError
from app.fetch.scrape import ScrapeError
from app.plugins.host import LoadedPlugin
from app.repositories.connections import ConnectionRepository
from app.repositories.sources import SourceRepository
from app.schemas.source_preview import (
    SearchMatchOut,
    SourceCapabilityOut,
    SourcePreviewOut,
    SourcePreviewRequest,
)
from app.services.ingest_context import HostContext
from app.services.instance_app import load_provider_apps
from app.services.plugin_auth import with_access_token
from app.services.source_preview_support import (
    PREVIEW_PER_HOUR,
    PREVIEW_TIMEOUT_S,
    PreviewCache,
    _full_config,
    _https,
    _no_log,
    _no_render,
    _no_scrape,
    _preview_items,
    _reason,
    _response,
    _search_match,
    _setup_params,
    _state_for_failure,
    _text,
)
from app.services.throttle import check_rate
from thedailytea_sdk.sdk import (
    PreviewKind,
    SearchQuery,
    TypedFailure,
    UrlMatch,
)


def _context(http: httpx.AsyncClient, now: dt.datetime) -> HostContext:
    return HostContext(
        http=http,
        render=_no_render,
        scrape=_no_scrape,
        state={},
        log=_no_log,
        now=lambda: now,
    )


async def _call_search(
    plugin: LoadedPlugin, ctx: Any, query: SearchQuery, timeout_s: float
) -> list[Any] | TypedFailure:
    fn = getattr(plugin.module, "search", None)
    if not callable(fn):
        return TypedFailure("plugin_crash", "plugin has no search entry")
    try:
        result = await asyncio.wait_for(fn(ctx, query), timeout=timeout_s)
    except (TimeoutError, httpx.TimeoutException):
        return TypedFailure("timeout", "search timed out")
    except httpx.TransportError as exc:
        return TypedFailure("unreachable", type(exc).__name__)
    except Exception as exc:
        return TypedFailure("plugin_crash", type(exc).__name__)
    if isinstance(result, TypedFailure):
        return result
    if not isinstance(result, list):
        return TypedFailure("schema_violation", "search returned neither candidates nor failure")
    return result


async def _call_fetch(
    plugin: LoadedPlugin, ctx: Any, config: dict[str, Any], timeout_s: float
) -> list[Any] | TypedFailure:
    try:
        result = await asyncio.wait_for(plugin.module.fetch(ctx, config), timeout=timeout_s)
    except (TimeoutError, httpx.TimeoutException):
        return TypedFailure("timeout", "preview fetch timed out")
    except httpx.TransportError as exc:
        return TypedFailure("unreachable", type(exc).__name__)
    except (RenderError, ScrapeError) as exc:
        return TypedFailure(exc.kind, exc.detail)
    except Exception as exc:
        return TypedFailure("plugin_crash", type(exc).__name__)
    if isinstance(result, TypedFailure):
        return result
    if not isinstance(result, list):
        return TypedFailure("schema_violation", "plugin returned neither items nor failure")
    return result


def _match_url(plugin: LoadedPlugin, value: str) -> UrlMatch | TypedFailure | None:
    fn = getattr(plugin.module, "match_url", None)
    if not callable(fn):
        return None
    try:
        result = fn(value)
    except Exception as exc:
        return TypedFailure("plugin_crash", type(exc).__name__)
    if result is None:
        return None
    if not isinstance(result, UrlMatch):
        return TypedFailure("schema_violation", "plugin match_url returned an unexpected shape")
    return result


async def _resolve_credentials(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    plugin_id: str,
    manifest: Mapping[str, Any],
    capability: SourceCapabilityOut,
    http: httpx.AsyncClient,
    now: dt.datetime,
    secrets_key: str | None,
    session_factory: async_sessionmaker[AsyncSession] | None,
    settings: Settings | None,
    provider_apps: Mapping[str, ProviderApp] | None,
    required: bool,
) -> tuple[dict[str, str], str | None]:
    schema_raw = manifest.get("config_schema")
    schema = schema_raw if isinstance(schema_raw, Mapping) else {}
    declared = secret_fields(dict(schema))
    requires = capability.name_search.requires if capability.name_search else "none"
    if requires == "connected_account":
        provider = manifest.get("auth_provider")
        if not isinstance(provider, str) or not provider:
            return ({}, "requires_account") if required else ({}, None)
        connections = await ConnectionRepository(session, user_id=user_id).list()
        connection = next(
            (one for one in connections if one.provider == provider and one.status == "connected"),
            None,
        )
        if connection is None:
            return ({}, "requires_account") if required else ({}, None)
        if secrets_key is None:
            return ({}, "auth_required")
        apps = provider_apps
        if apps is None and session_factory is not None and settings is not None:
            apps = await load_provider_apps(session_factory, settings)
        authorized = await with_access_token(
            session,
            user_id=user_id,
            provider=provider,
            config={"connection_id": str(connection.id)},
            http=http,
            secrets_key=secrets_key,
            provider_apps=apps or {},
            now=now,
        )
        if isinstance(authorized, TypedFailure):
            return ({}, authorized.kind) if required else ({}, None)
        token = authorized.get("access_token")
        return ({"access_token": token} if isinstance(token, str) and token else {}), None
    if requires not in ("api_key",) and not declared:
        return {}, None
    if requires == "none":
        return {}, None
    if not declared:
        return ({}, "requires_api_key") if required else ({}, None)
    blobs = await SourceRepository(session, user_id=user_id).list_secret_blobs_for_plugin(plugin_id)
    for blob in blobs:
        if secrets_key is None:
            return ({}, "auth_required") if required else ({}, None)
        try:
            stored = decrypt_secrets(blob, key=secrets_key)
        except SecretsUnreadableError:
            return ({}, "auth_required") if required else ({}, None)
        picked = {
            key: value
            for key, value in stored.items()
            if key in declared and isinstance(value, str) and value
        }
        if picked:
            return picked, None
    return ({}, "requires_api_key") if required else ({}, None)


async def _limit(
    session: AsyncSession, *, user_id: uuid.UUID, bucket: str, now: dt.datetime
) -> None:
    await check_rate(
        session,
        scope="source_preview",
        subject=f"{user_id}:{bucket}",
        limit=PREVIEW_PER_HOUR,
        now=now,
    )
    await session.commit()


def _cache_key(
    user_id: uuid.UUID, kind: PreviewKind, plugin_id: str | None, request: SourcePreviewRequest
) -> tuple[str, ...]:
    return (str(user_id), kind, plugin_id or "", request.input, str(request.limit))


def _sample_config(full: dict[str, Any], schema: Mapping[str, Any], limit: int) -> dict[str, Any]:
    props = schema.get("properties")
    prop = props.get("limit") if isinstance(props, Mapping) else None
    if isinstance(prop, Mapping) and isinstance(full.get("limit"), int):
        raw_low = prop.get("minimum")
        raw_high = prop.get("maximum")
        low: int = raw_low if isinstance(raw_low, int) and not isinstance(raw_low, bool) else 1
        high: int = (
            raw_high if isinstance(raw_high, int) and not isinstance(raw_high, bool) else limit
        )
        full["limit"] = max(low, min(high, limit))
    return full


async def _preview_url_with_plugin(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    request: SourcePreviewRequest,
    manifest: Mapping[str, Any],
    capability: SourceCapabilityOut,
    plugin: LoadedPlugin | None,
    plugin_id: str,
    match: UrlMatch,
    now: dt.datetime,
    http: httpx.AsyncClient,
    cache: PreviewCache,
    settings: Settings,
    session_factory: async_sessionmaker[AsyncSession] | None,
    secrets_key: str | None,
) -> SourcePreviewOut:
    schema_raw = manifest.get("config_schema")
    schema = schema_raw if isinstance(schema_raw, Mapping) else {}
    full = _full_config(dict(schema), match.config) if schema else None
    if full is None:
        return _response(
            kind="url",
            state="schema_violation",
            request=request,
            reason=_reason("schema_violation", plugin_id=plugin_id),
            plugin_id=plugin_id,
            display_name=_text(manifest.get("name"), 80),
            capability=capability,
            detected_provider=plugin_id,
        )
    patch = {key: full[key] for key in identity_keys(dict(schema))}
    source_name = _text(match.source_name, 100)
    canonical = _https(match.canonical_url)
    feed_urls = [url for url in (_https(one) for one in match.feed_urls) if url]
    title = _text(match.title, 160) or source_name
    base: dict[str, Any] = {
        "kind": "url",
        "request": request,
        "plugin_id": plugin_id,
        "display_name": _text(manifest.get("name"), 80),
        "capability": capability,
        "detected_provider": plugin_id,
        "canonical_url": canonical,
        "feed_urls": feed_urls,
        "source_name": source_name,
        "config": patch,
        "title": title,
    }
    if not capability.preview.url:
        return _response(
            **base,
            state="unsupported",
            available=False,
            reason=_reason("unsupported", plugin_id=plugin_id, **_setup_params(capability)),
        )
    if plugin is None:
        return _response(
            **base,
            state="unsupported",
            available=False,
            reason=_reason("unsupported", plugin_id=plugin_id, **_setup_params(capability)),
        )
    credentials, _ = await _resolve_credentials(
        session,
        user_id=user_id,
        plugin_id=plugin_id,
        manifest=manifest,
        capability=capability,
        http=http,
        now=now,
        secrets_key=secrets_key,
        session_factory=session_factory,
        settings=settings,
        provider_apps=None,
        required=False,
    )
    await _limit(session, user_id=user_id, bucket=f"{plugin_id}:url", now=now)
    cacheable = not credentials
    key = _cache_key(user_id, "url", plugin_id, request)
    if cacheable:
        cached = cache.get(key, now=now.timestamp())
        if cached is not None:
            return cached
    ctx = _context(http, now)
    config = {**full, **credentials}
    timeout_s = min(PREVIEW_TIMEOUT_S, float(plugin.manifest.timeout_s))
    outcome = await _call_fetch(plugin, ctx, config, timeout_s)
    if isinstance(outcome, TypedFailure):
        state = _state_for_failure(outcome)
        response = _response(
            **base,
            state=state,
            available=False,
            reason=_reason(state, plugin_id=plugin_id, **_setup_params(capability)),
        )
    else:
        items, total = _preview_items(outcome, request.limit)
        state = "ok" if total else "empty"
        response = _response(
            **base,
            state=state,
            items=items,
            item_count=total,
            available=True,
            reason=_reason(state, plugin_id=plugin_id, kind="url", mode="provider"),
        )
    if cacheable:
        cache.put(key, response, now=now.timestamp())
    return response


async def _preview_name(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    request: SourcePreviewRequest,
    manifest: Mapping[str, Any],
    capability: SourceCapabilityOut,
    plugin: LoadedPlugin | None,
    plugin_id: str,
    now: dt.datetime,
    http: httpx.AsyncClient,
    cache: PreviewCache,
    settings: Settings,
    session_factory: async_sessionmaker[AsyncSession] | None,
    secrets_key: str | None,
) -> SourcePreviewOut:
    display_name = _text(manifest.get("name"), 80)
    base: dict[str, Any] = {
        "kind": "name",
        "request": request,
        "plugin_id": plugin_id,
        "display_name": display_name,
        "capability": capability,
        "detected_provider": plugin_id,
    }
    search = capability.name_search
    if search is None or not capability.preview.name:
        return _response(
            **base,
            state="unsupported",
            available=False,
            reason=_reason("unsupported", plugin_id=plugin_id, **_setup_params(capability)),
        )
    if plugin is None:
        return _response(
            **base,
            state="unsupported",
            available=False,
            reason=_reason("unsupported", plugin_id=plugin_id, **_setup_params(capability)),
        )
    credentials, missing = await _resolve_credentials(
        session,
        user_id=user_id,
        plugin_id=plugin_id,
        manifest=manifest,
        capability=capability,
        http=http,
        now=now,
        secrets_key=secrets_key,
        session_factory=session_factory,
        settings=settings,
        provider_apps=None,
        required=True,
    )
    if missing in ("requires_api_key", "requires_account"):
        return _response(
            **base,
            state="unsupported",
            available=False,
            reason=_reason(missing, plugin_id=plugin_id, **_setup_params(capability)),
        )
    if missing is not None:
        return _response(
            **base,
            state="auth_required",
            available=False,
            reason=_reason("auth_required", plugin_id=plugin_id, **_setup_params(capability)),
        )
    await _limit(session, user_id=user_id, bucket=f"{plugin_id}:name", now=now)
    cacheable = search.requires == "none" and not credentials
    key = _cache_key(user_id, "name", plugin_id, request)
    if cacheable:
        cached = cache.get(key, now=now.timestamp())
        if cached is not None:
            return cached
    schema_raw = manifest.get("config_schema")
    schema = schema_raw if isinstance(schema_raw, Mapping) else {}
    if not schema:
        return _response(
            **base,
            state="schema_violation",
            available=False,
            reason=_reason("schema_violation", plugin_id=plugin_id),
        )
    ctx = _context(http, now)
    timeout_s = min(PREVIEW_TIMEOUT_S, float(plugin.manifest.timeout_s))
    found = await _call_search(
        plugin,
        ctx,
        SearchQuery(text=request.input, limit=request.limit, credentials=credentials),
        timeout_s,
    )
    if isinstance(found, TypedFailure):
        state = _state_for_failure(found)
        return _response(
            **base,
            state=state,
            available=False,
            reason=_reason(state, plugin_id=plugin_id, **_setup_params(capability)),
        )
    matches: list[SearchMatchOut] = []
    for raw in found:
        match = _search_match(
            raw, plugin_id=plugin_id, schema=dict(schema), credentials=credentials
        )
        if match is None:
            return _response(
                **base,
                state="parse_error",
                available=False,
                reason=_reason("parse_error", plugin_id=plugin_id, reason="unsafe_result"),
            )
        matches.append(match)
        if len(matches) >= request.limit:
            break
    if not matches:
        return _response(
            **base,
            state="no_results",
            available=False,
            reason=_reason("no_results", plugin_id=plugin_id, **_setup_params(capability)),
        )
    top = matches[0]
    full = _full_config(dict(schema), top.config)
    if full is None:
        return _response(
            **base,
            matches=matches,
            state="schema_violation",
            available=False,
            reason=_reason("schema_violation", plugin_id=plugin_id),
        )
    sample = _sample_config({**full, **credentials}, schema, request.limit)
    identity_base: dict[str, Any] = {
        **base,
        "matches": matches,
        "source_name": top.source_name,
        "config": top.config,
        "title": top.display_name,
        "canonical_url": top.url,
    }
    outcome = await _call_fetch(plugin, ctx, sample, timeout_s)
    if isinstance(outcome, TypedFailure):
        state = _state_for_failure(outcome)
        response = _response(
            **identity_base,
            state=state,
            available=False,
            reason=_reason(state, plugin_id=plugin_id, **_setup_params(capability)),
        )
    else:
        items, total = _preview_items(outcome, request.limit)
        state = "ok" if total else "empty"
        response = _response(
            **identity_base,
            state=state,
            items=items,
            item_count=total,
            available=True,
            reason=_reason(state, plugin_id=plugin_id, kind="name", mode=search.mode),
        )
    if cacheable:
        cache.put(key, response, now=now.timestamp())
    return response
