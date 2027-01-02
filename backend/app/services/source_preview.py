"""Non-mutating source preview and provider-name lookup through loaded plugins."""

from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
import logging
import uuid
from collections.abc import Mapping
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.core.connections import ProviderApp
from app.core.sources import InvalidSourceError
from app.core.sources.feed import normalize_feed
from app.core.sources.settings import InvalidConfigError, validate_create
from app.plugins.builtin import BUILTIN_PLUGINS_DIR
from app.plugins.host import LoadedPlugin, PluginHost
from app.repositories.plugins import list_loaded
from app.schemas.source_preview import (
    SourceCapabilityOut,
    SourcePreviewOut,
    SourcePreviewRequest,
)
from app.services.plugins import catalog_entry
from app.services.source_capabilities import capabilities_from_manifest
from app.services.source_preview_plugin import (
    _cache_key,
    _limit,
    _match_url,
    _preview_name,
    _preview_url_with_plugin,
)
from app.services.source_preview_support import (
    _FEED_ACCEPT,
    PREVIEW_TIMEOUT_S,
    PreviewCache,
    _feed_title,
    _https,
    _looks_like_feed,
    _looks_like_url,
    _PageMeta,
    _preview_items,
    _reason,
    _response,
    _setup_params,
    _state_for_failure,
    _state_for_status,
    _text,
    _web_recipe_draft,
)
from thedailytea_sdk.feedparse import parse_feed
from thedailytea_sdk.sdk import TypedFailure, UrlMatch

logger = logging.getLogger("app.source_preview")


async def _get_preview(http: httpx.AsyncClient, url: str) -> httpx.Response | TypedFailure:
    try:
        return await asyncio.wait_for(
            http.get(url, headers={"Accept": _FEED_ACCEPT}), timeout=PREVIEW_TIMEOUT_S
        )
    except (TimeoutError, httpx.TimeoutException):
        return TypedFailure("timeout", "preview timed out")
    except httpx.TransportError as exc:
        return TypedFailure("unreachable", type(exc).__name__)


async def _preview_feed(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    request: SourcePreviewRequest,
    manifest: Mapping[str, Any] | None,
    capability: SourceCapabilityOut | None,
    plugin_id: str | None,
    now: dt.datetime,
    http: httpx.AsyncClient,
    cache: PreviewCache,
    recipe_fallback: tuple[Mapping[str, Any], SourceCapabilityOut] | None = None,
) -> SourcePreviewOut:
    display_name = _text(manifest.get("name"), 80) if manifest else None
    base: dict[str, Any] = {
        "kind": "url",
        "request": request,
        "plugin_id": plugin_id,
        "display_name": display_name,
        "capability": capability,
        "detected_provider": plugin_id,
    }
    try:
        normalized = normalize_feed(request.input)
    except InvalidSourceError:
        return _response(
            **base,
            state="unsupported",
            available=False,
            reason=_reason("unsupported", plugin_id=plugin_id, setup_input="url"),
        )
    await _limit(session, user_id=user_id, bucket=f"{plugin_id or 'feed'}:feed", now=now)
    key = _cache_key(user_id, "url", plugin_id or "feed", request)
    cached = cache.get(key, now=now.timestamp())
    if cached is not None:
        return cached
    feed_base: dict[str, Any] = {
        **base,
        "source_name": normalized.name,
        "config": {"url": normalized.feed_url},
        "canonical_url": normalized.feed_url,
        "feed_urls": [normalized.feed_url],
    }

    async def finish_document(
        document: bytes,
        content_type: str,
        *,
        config_url: str,
        source_name: str,
        final_url: str,
        title_hint: str | None,
    ) -> SourcePreviewOut:
        if not _looks_like_feed(document, content_type):
            return _response(
                **base,
                state="no_feed",
                source_name=source_name,
                config=None,
                canonical_url=final_url,
                feed_urls=[config_url],
                title=title_hint,
                available=False,
                reason=_reason("no_feed", plugin_id=plugin_id, kind="url"),
            )
        parsed = parse_feed(document, stories=True, full_text=True, include_images=True)
        if isinstance(parsed, TypedFailure):
            state = _state_for_failure(parsed)
            return _response(
                **base,
                state=state,
                source_name=source_name,
                config={"url": config_url},
                canonical_url=final_url,
                feed_urls=[config_url],
                title=title_hint or _feed_title(document),
                available=False,
                reason=_reason(state, plugin_id=plugin_id, kind="url", mode="feed"),
            )
        items, total = _preview_items(parsed, request.limit)
        state = "ok" if total else "empty"
        title = _feed_title(document) or title_hint or source_name
        return _response(
            **base,
            state=state,
            source_name=source_name,
            config={"url": config_url},
            canonical_url=final_url,
            feed_urls=[config_url],
            title=title,
            items=items,
            item_count=total,
            available=True,
            reason=_reason(state, plugin_id=plugin_id, kind="url", mode="feed"),
        )

    response = await _get_preview(http, normalized.feed_url)
    if isinstance(response, TypedFailure):
        state = _state_for_failure(response)
        result = _response(
            **feed_base,
            state=state,
            available=False,
            reason=_reason(state, plugin_id=plugin_id, kind="url", mode="feed"),
        )
        cache.put(key, result, now=now.timestamp())
        return result
    status_state = _state_for_status(response.status_code)
    if status_state is not None:
        result = _response(
            **feed_base,
            state=status_state,
            available=False,
            reason=_reason(status_state, plugin_id=plugin_id, kind="url", mode="feed"),
        )
        cache.put(key, result, now=now.timestamp())
        return result
    final_url = _https(str(response.url)) or normalized.feed_url
    content_type = response.headers.get("content-type", "").lower()
    document = response.content
    if _looks_like_feed(document, content_type):
        result = await finish_document(
            document,
            content_type,
            config_url=normalized.feed_url,
            source_name=normalized.name,
            final_url=final_url,
            title_hint=None,
        )
        cache.put(key, result, now=now.timestamp())
        return result
    meta = _PageMeta()
    with contextlib.suppress(Exception):
        meta.feed(response.text)
    title = meta.title()
    links = meta.feed_urls(final_url)
    if len(links) > 1:
        result = _response(
            **base,
            state="multiple_feeds",
            source_name=title or normalized.name,
            config=None,
            canonical_url=final_url,
            feed_urls=links,
            title=title,
            available=False,
            reason=_reason("multiple_feeds", plugin_id=plugin_id, count=len(links)),
        )
    elif len(links) == 1:
        link = links[0]
        try:
            link_name = normalize_feed(link).name
        except InvalidSourceError:
            link_name = normalized.name
        second = await _get_preview(http, link)
        if isinstance(second, TypedFailure):
            state = _state_for_failure(second)
            result = _response(
                **base,
                state=state,
                source_name=title or link_name,
                config={"url": link},
                canonical_url=link,
                feed_urls=[link],
                title=title,
                available=False,
                reason=_reason(state, plugin_id=plugin_id, kind="url", mode="feed"),
            )
        else:
            second_state = _state_for_status(second.status_code)
            if second_state is not None:
                result = _response(
                    **base,
                    state=second_state,
                    source_name=title or link_name,
                    config={"url": link},
                    canonical_url=_https(str(second.url)) or link,
                    feed_urls=[link],
                    title=title,
                    available=False,
                    reason=_reason(second_state, plugin_id=plugin_id, kind="url", mode="feed"),
                )
            else:
                result = await finish_document(
                    second.content,
                    second.headers.get("content-type", "").lower(),
                    config_url=link,
                    source_name=link_name,
                    final_url=_https(str(second.url)) or link,
                    title_hint=title,
                )
    elif recipe_fallback is not None:
        row, cap = recipe_fallback
        schema_raw = row.get("config_schema")
        schema = schema_raw if isinstance(schema_raw, Mapping) else {}
        draft = _web_recipe_draft(response.text, final_url, request.limit) if schema else None
        full = None
        if draft is not None:
            try:
                full = validate_create(dict(schema), draft[0])
            except InvalidConfigError:
                full = None
        if draft is not None and full is not None:
            items, total = draft[1], draft[2]
            state = "ok" if total else "empty"
            result = _response(
                kind="url",
                request=request,
                plugin_id=row["id"],
                display_name=_text(row.get("name"), 80),
                capability=cap,
                detected_provider=row["id"],
                state=state,
                source_name=title or normalized.name,
                config=full,
                canonical_url=final_url,
                feed_urls=[],
                title=title,
                items=items,
                item_count=total,
                available=True,
                reason=_reason(state, plugin_id=row["id"], kind="url", mode="recipe"),
            )
        else:
            result = _response(
                **base,
                state="no_feed",
                source_name=title or normalized.name,
                config=None,
                canonical_url=final_url,
                feed_urls=[],
                title=title,
                available=False,
                reason=_reason("no_feed", plugin_id=plugin_id, kind="url"),
            )
    else:
        result = _response(
            **base,
            state="no_feed",
            source_name=title or normalized.name,
            config=None,
            canonical_url=final_url,
            feed_urls=[],
            title=title,
            available=False,
            reason=_reason("no_feed", plugin_id=plugin_id, kind="url"),
        )
    cache.put(key, result, now=now.timestamp())
    return result


def _recipe_fallback(
    rows: list[dict[str, Any]],
) -> tuple[Mapping[str, Any], SourceCapabilityOut] | None:
    for row in rows:
        capability = capabilities_from_manifest(row)
        if capability.setup_input == "url" and not capability.url_extract:
            return row, capability
    return None


def load_api_plugins(settings: Settings) -> dict[str, LoadedPlugin]:
    """Discover the plugins the API may invoke for preview/search on demand."""
    loaded, _ = PluginHost(BUILTIN_PLUGINS_DIR, settings.plugins_dir).discover()
    return {plugin.manifest.id: plugin for plugin in loaded}


async def preview_source(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    request: SourcePreviewRequest,
    now: dt.datetime,
    http: httpx.AsyncClient,
    plugins: Mapping[str, LoadedPlugin],
    cache: PreviewCache,
    settings: Settings,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
    provider_apps: Mapping[str, ProviderApp] | None = None,
) -> SourcePreviewOut:
    """Preview one typed source input without writing any source, run or item."""
    secrets_key = settings.secrets_key.get_secret_value()
    if request.plugin_id is not None:
        manifest = await catalog_entry(session, request.plugin_id)
        capability = capabilities_from_manifest(manifest)
        plugin = plugins.get(request.plugin_id)
        display_name = _text(manifest.get("name"), 80)
        match: UrlMatch | None = None
        if plugin is not None:
            found_match = _match_url(plugin, request.input)
            if isinstance(found_match, TypedFailure):
                state = _state_for_failure(found_match)
                return _response(
                    kind="url",
                    state=state,
                    request=request,
                    reason=_reason(state, plugin_id=request.plugin_id),
                    plugin_id=request.plugin_id,
                    display_name=display_name,
                    capability=capability,
                    detected_provider=request.plugin_id,
                )
            match = found_match
        if match is not None:
            return await _preview_url_with_plugin(
                session,
                user_id=user_id,
                request=request,
                manifest=manifest,
                capability=capability,
                plugin=plugin,
                plugin_id=request.plugin_id,
                match=match,
                now=now,
                http=http,
                cache=cache,
                settings=settings,
                session_factory=session_factory,
                secrets_key=secrets_key,
            )
        has_match_fn = plugin is not None and callable(getattr(plugin.module, "match_url", None))
        if _looks_like_url(request.input):
            if capability.preview.url and not has_match_fn:
                rows = await list_loaded(session)
                return await _preview_feed(
                    session,
                    user_id=user_id,
                    request=request,
                    manifest=manifest,
                    capability=capability,
                    plugin_id=request.plugin_id,
                    now=now,
                    http=http,
                    cache=cache,
                    recipe_fallback=_recipe_fallback(rows),
                )
            return _response(
                kind="url",
                state="unsupported",
                request=request,
                reason=_reason(
                    "unsupported",
                    plugin_id=request.plugin_id,
                    **_setup_params(capability),
                ),
                plugin_id=request.plugin_id,
                display_name=display_name,
                capability=capability,
                detected_provider=request.plugin_id,
                available=False,
            )
        if capability.name_search is not None and capability.preview.name:
            return await _preview_name(
                session,
                user_id=user_id,
                request=request,
                manifest=manifest,
                capability=capability,
                plugin=plugin,
                plugin_id=request.plugin_id,
                now=now,
                http=http,
                cache=cache,
                settings=settings,
                session_factory=session_factory,
                secrets_key=secrets_key,
            )
        return _response(
            kind="name",
            state="unsupported",
            request=request,
            reason=_reason("unsupported", plugin_id=request.plugin_id, **_setup_params(capability)),
            plugin_id=request.plugin_id,
            display_name=display_name,
            capability=capability,
            detected_provider=request.plugin_id,
            available=False,
        )
    rows = await list_loaded(session)
    capabilities = {row["id"]: capabilities_from_manifest(row) for row in rows}
    matches: list[tuple[Mapping[str, Any], SourceCapabilityOut, LoadedPlugin, UrlMatch]] = []
    for row in rows:
        capability = capabilities[row["id"]]
        if not capability.url_extract:
            continue
        plugin = plugins.get(row["id"])
        if plugin is None:
            continue
        found = _match_url(plugin, request.input)
        if isinstance(found, TypedFailure):
            state = _state_for_failure(found)
            return _response(
                kind="url",
                state=state,
                request=request,
                reason=_reason(state, plugin_id=row["id"]),
                plugin_id=row["id"],
                display_name=_text(row.get("name"), 80),
                capability=capability,
                detected_provider=row["id"],
            )
        if found is not None:
            matches.append((row, capability, plugin, found))
    if len(matches) > 1:
        return _response(
            kind="url",
            state="ambiguous",
            request=request,
            reason=_reason("ambiguous", providers=[row["id"] for row, _, _, _ in matches]),
            available=False,
        )
    if len(matches) == 1:
        row, capability, plugin, match = matches[0]
        return await _preview_url_with_plugin(
            session,
            user_id=user_id,
            request=request,
            manifest=row,
            capability=capability,
            plugin=plugin,
            plugin_id=row["id"],
            match=match,
            now=now,
            http=http,
            cache=cache,
            settings=settings,
            session_factory=session_factory,
            secrets_key=secrets_key,
        )
    generic = next(
        (
            row
            for row in rows
            if capabilities[row["id"]].url_extract
            and capabilities[row["id"]].preview.url
            and capabilities[row["id"]].setup_input == "url"
            and not (
                plugins.get(row["id"]) is not None
                and callable(getattr(plugins[row["id"]].module, "match_url", None))
            )
        ),
        None,
    )
    fallback = _recipe_fallback(rows)
    if generic is not None:
        return await _preview_feed(
            session,
            user_id=user_id,
            request=request,
            manifest=generic,
            capability=capabilities[generic["id"]],
            plugin_id=generic["id"],
            now=now,
            http=http,
            cache=cache,
            recipe_fallback=fallback,
        )
    return await _preview_feed(
        session,
        user_id=user_id,
        request=request,
        manifest=None,
        capability=None,
        plugin_id=None,
        now=now,
        http=http,
        cache=cache,
        recipe_fallback=fallback,
    )
