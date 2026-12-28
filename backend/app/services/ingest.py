"""Ingest one source into the pool (docs/plugins.md §2, §6; user-flows §2).

Runs only in the worker: fetch through the shared layer, validate each item,
append a version on change, and write a `source_runs` row.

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
from typing import Any, cast

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.connections import ProviderApp
from app.core.source_secrets import SecretsUnreadableError, decrypt_secrets
from app.fetch.policy import STEALTH, FetchPolicyDecision
from app.fetch.render import RenderError
from app.fetch.scrape import ScrapeService
from app.plugins.host import LoadedPlugin
from app.plugins.sdk import RenderedPage, TypedFailure
from app.repositories.errors import NotFoundError
from app.repositories.pool import PoolRepository
from app.repositories.source_defer import SourceDeferRepository
from app.repositories.source_names import SourceNameRepository
from app.repositories.sources import SourceRepository
from app.services.clock import utcnow
from app.services.fetch_policy import decision_for_source
from app.services.ingest_context import HostContext, _plugin_log
from app.services.ingest_result import IngestResult, finish_state, when
from app.services.ingest_store import store_batch, version_row
from app.services.music_follows import plugin_follows
from app.services.picture_sizes import budget_for
from app.services.plugin_auth import prepare_for_plugin
from app.services.plugin_fetch import fetch_with_auth_retry

logger = logging.getLogger("app.ingest")
_DETAIL_MAX = 200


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


async def _no_render(url: str) -> RenderedPage:
    """A render call in a process without the capability (tests, API-side paths)."""
    raise RenderError("unreachable", "render capability unavailable in this process")


def _render_for_policy(
    render: Callable[[str], Awaitable[RenderedPage]] | None,
    *,
    policy: FetchPolicyDecision,
    plugin: LoadedPlugin,
) -> Callable[[str], Awaitable[RenderedPage]]:
    """Gate the browser capability by account policy and manifest declaration."""
    if policy.mode != STEALTH:

        async def refused_stealth(url: str) -> RenderedPage:
            raise RenderError("unreachable", "stealth render disabled by safe opt-out")

        return refused_stealth
    if not plugin.manifest.capabilities.render:

        async def undeclared(url: str) -> RenderedPage:
            raise RenderError("unreachable", "plugin did not declare the render capability")

        return undeclared
    if render is None:
        return _no_render
    opted_in = cast(Callable[..., Awaitable[RenderedPage]], render)

    async def stealth_render(url: str) -> RenderedPage:
        return await opted_in(url, solve_cloudflare=True)

    return stealth_render


def _client_for_policy(
    http: httpx.AsyncClient, policy: FetchPolicyDecision
) -> tuple[httpx.AsyncClient, bool]:
    """A per-source client for the stealth default; safe opt-out uses the shared client."""
    if policy.mode != STEALTH:
        return http, False
    rebuild = getattr(http, "_tea_rebuild", None)
    if not callable(rebuild) or not isinstance(getattr(http, "_tea_mode", None), str):
        return http, False
    return rebuild(STEALTH), True


def _declared(raw: dict[str, Any], produces: set[str]) -> bool:
    """Whether the item is one of the manifest's declared `type@version` pairs."""
    return f"{raw.get('type')}@{raw.get('schema_version')}" in produces


def _stated_name(raw: dict[str, Any]) -> str | None:
    """The publisher's own name on an item, or `None` (ADR-0095 §2).

    A plugin states its name as `payload.source_name`; a non-string or blank
    value is not a name, and a plugin that states nothing writes no key.
    """
    payload = raw.get("payload")
    name = payload.get("source_name") if isinstance(payload, dict) else None
    return name.strip() if isinstance(name, str) and name.strip() else None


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
    on_stage: Callable[[str, int, str], None] | None = None,
    fence: tuple[int, str, int] | None = None,
) -> IngestResult:
    """Fetch one source and write what changed. The caller commits.

    `secrets_key` decrypts the source's secrets for the plugin (docs/plugins.md).
    A source with secrets and no key, or a key that does not fit, fails as
    `auth_required` without calling the plugin.

    A plugin whose manifest declares an `[auth] provider` gets a fresh
    `access_token` for the source's `connection_id`, using the instance's app
    from `provider_apps` (docs/plugins.md). A refused token gets one retry.

    The ingest records a picture's size from its header and writes the version; it no longer
    decodes. The decode — the whole file, the subject, the cut-out — is the worker's background
    and first-edition pass, off the reader's path (ADR-0136).
    """

    def report(stage: str, started: float, outcome: str) -> None:
        if on_stage is not None:
            try:
                on_stage(stage, round((time.monotonic() - started) * 1000), outcome)
            except Exception as exc:
                logger.warning("ingest telemetry failed: %s", type(exc).__name__)

    sources = SourceRepository(session, user_id=user_id)
    names = SourceNameRepository(session, user_id=user_id)
    pool = PoolRepository(session, user_id=user_id)
    source = await sources.get(source_id)
    plugin_state = await sources.get_plugin_state(source_id)
    policy = decision_for_source(source)

    # Disabled or archived is a user choice: no run row, no health change.
    if not source.enabled or source.archived:
        return IngestResult(source_id, "skipped", None, 0, 0, 0)

    clock = time.monotonic()
    plugin = plugins.get(source.plugin_id)
    config = await _plugin_config(sources, source_id, dict(source.config), secrets_key)
    provider, config = await prepare_for_plugin(
        session,
        user_id=user_id,
        plugin=plugin,
        config=config,
        http=http,
        secrets_key=secrets_key,
        provider_apps=provider_apps,
        now=now(),
    )
    run_id = await pool.start_run(
        source_id,
        started_at=now(),
        fetch_policy=policy.mode,
        policy_reason=policy.reason,
    )
    seen = new = invalid = 0
    pending = pictures_skipped = plugin_skipped = 0
    next_check: dt.datetime | None = None
    error_code: str | None = None
    error_detail: str | None = None

    if plugin is None:
        outcome: list[Any] | TypedFailure = TypedFailure(
            "plugin_crash", f"plugin not loaded: {source.plugin_id}"
        )
    elif isinstance(config, TypedFailure):
        outcome = config
    else:
        # `accounting` is this run's report, never last run's: carrying it over would count
        # a debt twice (runs 1+2's pending shown again on run 3).
        prior_state = {k: v for k, v in plugin_state.items() if k != "accounting"}
        policy_http, owns_client = _client_for_policy(http, policy)
        gated_render = _render_for_policy(render, policy=policy, plugin=plugin)
        scraper = ScrapeService(http=policy_http, render=gated_render)
        context = HostContext(
            http=policy_http,
            render=gated_render,
            scrape=scraper.scrape,
            state=prior_state,
            log=_plugin_log(source_id, source.plugin_id),
            now=now,
            follows=await plugin_follows(
                session, user_id=user_id, consume=plugin.manifest.consume_follows
            ),
        )
        fetch_started = time.monotonic()
        try:
            outcome = await fetch_with_auth_retry(
                session,
                user_id=user_id,
                provider=provider,
                plugin=plugin,
                ctx=context,
                config=config,
                http=http,
                secrets_key=secrets_key,
                provider_apps=provider_apps,
                now=now(),
            )
        except BaseException as exc:
            report(
                "fetch",
                fetch_started,
                "cancelled" if isinstance(exc, asyncio.CancelledError) else "failed",
            )
            raise
        finally:
            if owns_client:
                await policy_http.aclose()
        report("fetch", fetch_started, "failed" if isinstance(outcome, TypedFailure) else "ok")
        await _save_plugin_state(sources, source_id, context.state)
        accounting = context.state.get("accounting")
        if isinstance(accounting, dict):
            pending = int(accounting.get("pending", 0))
            plugin_skipped = int(accounting.get("skipped_by_budget", 0))
        next_check = when(context.state.get("next_check_at"))
    try:
        await SourceDeferRepository(session, user_id=user_id).set_next_fetch_at(
            source_id, next_check
        )
    except NotFoundError:  # a stand-in session in a test, or a source removed mid-run
        logger.warning("next-check not stored: source=%s", source_id)

    if isinstance(outcome, TypedFailure):
        status = "failed"
        error_code, error_detail = outcome.kind, outcome.detail[:_DETAIL_MAX]
    else:
        fetched_at = now()
        # Valid, run-deduped items ready for the pool: three round trips for the whole run
        # (see `store_batch`), plus one header read per unsized picture. The ingest records the
        # size and nothing more (ADR-0136); the decode is the worker's pass, off the reader's path.
        # The per-item semantics (validity, first-wins dedupe, version diff) are unchanged.
        rows: list[dict[str, Any]] = []
        external_ids: set[str] = set()
        stated_name: str | None = None
        pictures = budget_for(http)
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
            rows.append(version_row(raw))
            if stated_name is None:
                stated_name = _stated_name(raw)
        store_started = time.monotonic()
        try:
            new = await store_batch(
                pool, source_id, rows, fetched_at, pictures, fence=fence, source_run_id=run_id
            )
        except BaseException as exc:
            report(
                "store",
                store_started,
                "cancelled" if isinstance(exc, asyncio.CancelledError) else "failed",
            )
            raise
        report("store", store_started, "ok")
        pictures_skipped = int(pictures.stats().get("skipped", 0))
        # The host owns the row: the run's first stated name refreshes the source's.
        if stated_name is not None:
            await names.set_stated_name(source_id=source_id, stated_name=stated_name)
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
    skipped_by_budget = pictures_skipped + plugin_skipped
    state, reason = finish_state(
        status=status,
        error_code=error_code,
        pending=pending,
        skipped_by_budget=skipped_by_budget,
    )
    logger.info(
        "ingest source=%s status=%s state=%s error=%s seen=%d new=%d invalid=%d"
        " pending=%d skipped_by_budget=%d",
        source_id,
        status,
        state,
        error_code,
        seen,
        new,
        invalid,
        pending,
        skipped_by_budget,
    )
    return IngestResult(
        source_id,
        status,
        error_code,
        seen,
        new,
        invalid,
        items_pending=pending,
        pictures_skipped=pictures_skipped,
        next_check_at=next_check,
        skipped_by_budget=skipped_by_budget,
        state=state,
        reason=reason,
    )
