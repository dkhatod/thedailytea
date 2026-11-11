"""Ingest one source into the pool (docs/plugins.md §2, §6; user-flows §2).

Runs only in the worker. Calls the plugin's `fetch(ctx, config)` through the
shared fetch layer, validates each item, and appends a version when content
changed (`app.composition.versions`). Every run writes a `source_runs` row.

**Fail small.** Nothing a plugin does — a typed failure, a timeout, a network
error, an exception — escapes `run_ingest`. It becomes a `failed` run and a
health change on that one source.

**No content in logs.** Log lines carry ids, counts and error codes only.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import logging
import time
import uuid
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.versions import content_hash, should_insert_version
from app.core.connections import NeedsReconnectError, ProviderApp, ProviderUnavailableError
from app.core.source_secrets import SecretsUnreadableError, decrypt_secrets
from app.core.sources.canonical import CANONICAL_URL_VERSION, canonical_url
from app.fetch.render import RenderError
from app.fetch.scrape import ScrapeError, ScrapeService
from app.plugins.host import LoadedPlugin
from app.plugins.sdk import RenderedPage, ScrapedPage, ScrapeRecipe, TypedFailure
from app.repositories.errors import NotFoundError
from app.repositories.pool import PoolRepository
from app.repositories.sources import SourceRepository
from app.services.clock import utcnow
from app.services.connections import access_token

logger = logging.getLogger("app.ingest")

# `content_hash_version` on item_versions: bump when STABLE_FIELDS changes.
# 3: `paywall` joined the allowlist (docs/adr/0070). A claim that changes
# printability now appends a version; an item stored before this lands gets one
# extra version on its next fetch, which is the only way an append-only store
# can pick the claim up.
CONTENT_HASH_VERSION = 3
_DETAIL_MAX = 200

_LOG_LEVELS = {
    "debug": logging.DEBUG,
    "info": logging.INFO,
    "warning": logging.WARNING,
    "error": logging.ERROR,
}


def _no_log(*_: object, **__: object) -> None:
    return None


def _plugin_log(source_id: uuid.UUID, plugin_id: str) -> Callable[..., None]:
    """`ctx.log`, bound to one source, so a plugin's own note reaches the log.

    The plugin chooses the words, so §13 (no item content, no secrets) is the
    plugin's rule; the host adds which source and plugin said it, and refuses a
    level it does not know rather than failing the fetch.
    """

    def log(level: str, message: str, *args: object) -> None:
        logger.log(
            _LOG_LEVELS.get(str(level).lower(), logging.INFO),
            "plugin=%s source=%s " + message,
            plugin_id,
            source_id,
            *args,
        )

    return log


@dataclass
class HostContext:
    """The `FetchContext` the host hands a plugin (app.plugins.sdk)."""

    http: httpx.AsyncClient
    render: Callable[[str], Awaitable[RenderedPage]] | None = None
    scrape: Callable[[ScrapeRecipe], Awaitable[ScrapedPage]] | None = None
    state: dict[str, object] = field(default_factory=dict)
    log: Callable[..., None] = _no_log
    now: Callable[[], dt.datetime] = utcnow


@dataclass(frozen=True)
class IngestResult:
    source_id: uuid.UUID
    status: str  # ok | partial | failed | skipped
    error_code: str | None
    items_seen: int
    items_new: int
    items_invalid: int


def _valid(item: object) -> bool:
    """The envelope check (docs/plugins.md §3). Invalid items are dropped and counted."""
    if not isinstance(item, dict):
        return False
    published = item.get("published_at")
    return (
        isinstance(item.get("type"), str)
        and bool(item["type"])
        and isinstance(item.get("schema_version"), int)
        and item["schema_version"] >= 1
        and isinstance(item.get("external_id"), str)
        and bool(item["external_id"].strip())
        and isinstance(item.get("title", ""), str)
        and isinstance(item.get("url", ""), str)
        and isinstance(item.get("payload"), dict)
        and (
            published is None
            or (isinstance(published, dt.datetime) and published.tzinfo is not None)
        )
    )


async def _call_plugin(
    plugin: LoadedPlugin, ctx: HostContext, config: dict[str, Any]
) -> list[Any] | TypedFailure:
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


async def _plugin_config(
    sources: SourceRepository,
    source_id: uuid.UUID,
    config: dict[str, Any],
    secrets_key: str | None,
) -> dict[str, Any] | TypedFailure:
    """The config the plugin gets: the stored config plus its decrypted secrets.

    Secrets reach the plugin that declared them, and nothing else.
    """
    token = await sources.get_secrets(source_id)
    if token is None:
        return config
    if secrets_key is None:
        return TypedFailure("auth_required", "source secrets unavailable")
    try:
        return {**config, **decrypt_secrets(token, key=secrets_key)}
    except SecretsUnreadableError:
        return TypedFailure("auth_required", "source secrets unreadable")


async def _with_access_token(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    provider: str,
    config: dict[str, Any],
    http: httpx.AsyncClient,
    secrets_key: str | None,
    provider_apps: Mapping[str, ProviderApp] | None,
    now: dt.datetime,
) -> dict[str, Any] | TypedFailure:
    """The config plus a fresh `access_token` for the source's connected account.

    The source's `connection_id` is looked up **through its owner**, so a source
    can never borrow someone else's account. The token lives in this call's
    config only: it is not stored, and the plugin never sees the refresh token
    or the app's secret (docs/adr/0111). A connection that needs signing in
    again is `auth_required`; the provider being down is `unreachable`.
    """
    raw = config.get("connection_id")
    try:
        connection_id = uuid.UUID(str(raw))
    except ValueError:
        return TypedFailure("auth_required", "no connected account")
    app = (provider_apps or {}).get(provider)
    if app is None or secrets_key is None:
        return TypedFailure("auth_required", f"{provider} is not set up on this instance")
    try:
        token = await access_token(
            session,
            user_id=user_id,
            connection_id=connection_id,
            app=app,
            secrets_key=secrets_key,
            http=http,
            now=now,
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


async def _no_render(url: str) -> RenderedPage:
    """A render call in a process without the capability (tests, API-side paths)."""
    raise RenderError("unreachable", "render capability unavailable in this process")


def _declared(raw: dict[str, Any], produces: set[str]) -> bool:
    """Whether the item is one of the manifest's declared `type@version` pairs."""
    return f"{raw.get('type')}@{raw.get('schema_version')}" in produces


async def _save_plugin_state(
    sources: SourceRepository, source_id: uuid.UUID, state: dict[str, object]
) -> None:
    """Persist plugin state, but never fail a run because a plugin put a
    non-JSON value in it. The state is advisory; the item store is not.
    """
    try:
        json.dumps(state)
    except (TypeError, ValueError):
        logger.warning("plugin state for source=%s is not JSON-serialisable", source_id)
        return
    await sources.set_plugin_state(source_id, state)


async def run_ingest(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    plugins: Mapping[str, LoadedPlugin],
    http: httpx.AsyncClient,
    now: Callable[[], dt.datetime] = utcnow,
    secrets_key: str | None = None,
    render: Callable[[str], Awaitable[RenderedPage]] | None = None,
    provider_apps: Mapping[str, ProviderApp] | None = None,
) -> IngestResult:
    """Fetch one source and write what changed. The caller commits.

    `secrets_key` decrypts the source's secrets for the plugin (docs/adr/0014).
    A source with secrets and no key, or a key that does not fit, fails as
    `auth_required` without calling the plugin.

    A plugin whose manifest declares an `[auth] provider` gets a fresh
    `access_token` for the source's `connection_id`, using the instance's app
    from `provider_apps` (docs/adr/0111).
    """
    sources = SourceRepository(session, user_id=user_id)
    pool = PoolRepository(session, user_id=user_id)
    source = await sources.get(source_id)
    plugin_state = await sources.get_plugin_state(source_id)
    scraper = ScrapeService(http=http, render=render)

    # A disabled or archived source is a user choice, not a failure: no run
    # row, no health change, nothing fetched.
    if not source.enabled or source.archived:
        return IngestResult(source_id, "skipped", None, 0, 0, 0)

    clock = time.monotonic()
    plugin = plugins.get(source.plugin_id)
    config = await _plugin_config(sources, source_id, dict(source.config), secrets_key)
    provider = plugin.manifest.auth_provider if plugin is not None else None
    if provider and not isinstance(config, TypedFailure):
        # Before the run row: getting a token commits, or rolls back, its transaction.
        config = await _with_access_token(
            session,
            user_id=user_id,
            provider=provider,
            config=config,
            http=http,
            secrets_key=secrets_key,
            provider_apps=provider_apps,
            now=now(),
        )
    run_id = await pool.start_run(source_id, started_at=now())

    if plugin is None:
        outcome: list[Any] | TypedFailure = TypedFailure(
            "plugin_crash", f"plugin not loaded: {source.plugin_id}"
        )
    elif isinstance(config, TypedFailure):
        outcome = config
    else:
        context = HostContext(
            http=http,
            render=render or _no_render,
            scrape=scraper.scrape,
            state=dict(plugin_state),
            log=_plugin_log(source_id, source.plugin_id),
            now=now,
        )
        outcome = await _call_plugin(plugin, context, config)
        await _save_plugin_state(sources, source_id, context.state)

    seen = new = invalid = 0
    error_code: str | None = None
    error_detail: str | None = None
    if isinstance(outcome, TypedFailure):
        status = "failed"
        error_code, error_detail = outcome.kind, outcome.detail[:_DETAIL_MAX]
    else:
        fetched_at = now()
        # Valid, run-deduped items ready for the pool. The writes are three
        # round trips for the whole run, not one chain per item (see
        # `_store_batch`); the per-item semantics (validity, first-wins
        # dedupe, version diff) are unchanged.
        rows: list[dict[str, Any]] = []
        external_ids: set[str] = set()
        declared = set(plugin.manifest.produces) if plugin is not None else set()
        for raw in outcome:
            seen += 1
            if not _valid(raw) or not _declared(raw, declared):
                invalid += 1
                continue
            external_id = raw["external_id"].strip()
            if external_id in external_ids:
                continue  # the feed listed the same entry twice
            external_ids.add(external_id)
            rows.append(_version_row(raw))
        new = await _store_batch(pool, source_id, rows, fetched_at)
        status = "partial" if invalid else "ok"

    await pool.finish_run(
        run_id,
        status=status,
        finished_at=now(),
        duration_ms=int((time.monotonic() - clock) * 1000),
        items_seen=seen,
        items_new=new,
        items_invalid=invalid,
        error_code=error_code,
        error_detail=error_detail,
    )
    await sources.record_outcome(source_id, ok=status != "failed")
    logger.info(
        "ingest source=%s status=%s error=%s seen=%d new=%d invalid=%d",
        source_id,
        status,
        error_code,
        seen,
        new,
        invalid,
    )
    return IngestResult(source_id, status, error_code, seen, new, invalid)


def _version_row(raw: dict[str, Any]) -> dict[str, Any]:
    """One version row from a fetched item. The pool owns the SQL."""
    title = raw.get("title") or None
    url = raw.get("url") or None
    published_at = raw.get("published_at")
    hashed = {
        **raw["payload"],
        "type": raw["type"],
        "schema_version": raw["schema_version"],
        "title": title,
        "url": url,
        "payload_published_at": raw["payload"].get("published_at"),
        "published_at": published_at.isoformat() if published_at else None,
    }
    canonical = canonical_url(url)
    return {
        "external_id": raw["external_id"].strip(),
        "type": raw["type"],
        "schema_version": raw["schema_version"],
        "title": title,
        "url": url,
        "canonical_url": canonical,
        "canonical_url_version": CANONICAL_URL_VERSION if canonical else None,
        "published_at": published_at,
        "payload": raw["payload"],
        "content_hash": content_hash(hashed),
        "content_hash_version": CONTENT_HASH_VERSION,
    }


async def _store_batch(
    pool: PoolRepository,
    source_id: uuid.UUID,
    rows: list[dict[str, Any]],
    fetched_at: dt.datetime,
) -> int:
    """Write the run's changed versions; returns how many were appended.

    Three round trips for the whole run: resolve every identity, read every
    latest hash, insert the changed versions in one executemany. The version
    diff is `should_insert_version` from `app.composition.versions`, the same
    rule the per-item path used.
    """
    if not rows:
        return 0
    item_ids = await pool.resolve_item_ids(source_id, [row["external_id"] for row in rows])
    latest = await pool.latest_hashes([item_ids[row["external_id"]] for row in rows])
    changed = [
        {**row, "item_id": item_ids[row["external_id"]], "fetched_at": fetched_at}
        for row in rows
        if should_insert_version(
            new_hash=row["content_hash"],
            latest_hash=latest.get(item_ids[row["external_id"]]),
        )
    ]
    await pool.insert_versions(changed)
    return len(changed)
