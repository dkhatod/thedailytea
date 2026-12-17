"""Fetch a paper's sources: before a manual compose, and as scheduled ingest.

Two callers. A **first edition** refreshes before `ComposeService.compose` (the reader has just
chosen the sources and the pool is empty). Every other compose prints the pool as it stands: the
scheduler's `ingest` job already fetched at slot - lead (`fresh_since` skips sources fetched in
that window), and a reader who wants one source now fetches it from its own screen. Refreshing on
every manual compose re-fetched all sources and cancelled them at the deadline — 20 s per compose,
measured 2026-12-02 (docs/composition.md §1).

Rules:

- **Bounded, and the deadline defers.** Every live source is fetched concurrently until
  `deadline_s`; a source cut short writes `next_fetch_at = now + DEFER_AFTER_S` and is
  owed until then — never a silent cancel (`refresh_defer`). A refused source states its
  reason on its run, never the edition (principle 4).
- **One transaction per source**, committed as soon as it finishes, so one
  source's database error cannot roll back another's items.
- **Never raises** for a source failure. The returned results say what
  happened; `source_runs` and `source_state` record it.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import time
import uuid
from collections.abc import Awaitable, Callable, Mapping

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.connections import ProviderApp
from app.plugins.host import LoadedPlugin
from app.plugins.sdk import RenderedPage
from app.repositories.source_defer import SourceDeferRepository
from app.repositories.sources import SourceRepository
from app.services.clock import utcnow
from app.services.ingest import IngestResult, run_ingest
from app.services.refresh_defer import due_source_ids, record_deferrals
from app.services.refresh_wait import wait_for_sources

logger = logging.getLogger("app.refresh")

DEFAULT_DEADLINE_S = 20.0

#: A first edition backfills a cold pool: one 20-post source decodes pictures for ~50 s cold.
FIRST_EDITION_DEADLINE_S = 300.0


async def refresh_profile_sources(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    plugins: Mapping[str, LoadedPlugin],
    http: httpx.AsyncClient,
    deadline_s: float = DEFAULT_DEADLINE_S,
    settle_after_s: float | None = None,
    now: Callable[[], dt.datetime] = utcnow,
    fresh_since: dt.datetime | None = None,
    secrets_key: str | None = None,
    render: Callable[[str], Awaitable[RenderedPage]] | None = None,
    provider_apps: Mapping[str, ProviderApp] | None = None,
    on_source: Callable[[uuid.UUID, int, str], None] | None = None,
    on_stage: Callable[[uuid.UUID, str, int, str], None] | None = None,
    fence: tuple[int, str, int] | None = None,
) -> list[IngestResult]:
    """Ingest every enabled, unmuted source linked to the paper. See module doc.

    With `fresh_since`, a source whose latest run succeeded at or after it is
    already fresh and is skipped.
    """
    async with session_factory() as session:
        linked = await SourceRepository(session, user_id=user_id).list_for_profile(profile_id)
        not_before = await SourceDeferRepository(session, user_id=user_id).next_fetch_at_map()
    source_ids = due_source_ids(linked, fresh_since, now=now(), not_before=not_before)

    async def run_batch(ids: list[uuid.UUID]) -> tuple[list[IngestResult], list[uuid.UUID]]:
        deferred: list[uuid.UUID] = []

        async def one(source_id: uuid.UUID) -> IngestResult | None:
            started = time.monotonic()
            outcome = "failed"
            async with session_factory() as session:
                try:
                    result = await run_ingest(
                        session,
                        user_id=user_id,
                        source_id=source_id,
                        plugins=plugins,
                        http=http,
                        now=now,
                        secrets_key=secrets_key,
                        render=render,
                        provider_apps=provider_apps,
                        on_stage=(
                            (
                                lambda stage, duration, status: on_stage(
                                    source_id, stage, duration, status
                                )
                            )
                            if on_stage is not None
                            else None
                        ),
                        fence=fence,
                    )
                    await session.commit()
                    outcome = result.status
                    return result
                except asyncio.CancelledError:
                    outcome = "deferred"
                    deferred.append(source_id)
                    raise
                except Exception as exc:  # a database error on one source stays there
                    await session.rollback()
                    logger.warning("refresh source=%s error=%s", source_id, type(exc).__name__)
                    return None
                finally:
                    if on_source is not None:
                        try:
                            on_source(
                                source_id, round((time.monotonic() - started) * 1000), outcome
                            )
                        except Exception as exc:
                            logger.warning("source telemetry failed: %s", type(exc).__name__)

        tasks = [asyncio.create_task(one(source_id)) for source_id in ids]
        if not tasks:
            return [], []
        done = await wait_for_sources(tasks, deadline_s=deadline_s, settle_after_s=settle_after_s)
        return done, deferred

    results, deferred = await run_batch(source_ids)
    if not source_ids:
        return []
    # A deferral past the source's own retention window is a priority backfill: attempt the
    # source once more in this refresh, then bound whatever is cut again inside the window.
    backfill = await record_deferrals(
        session_factory, user_id=user_id, source_ids=deferred, now=now()
    )
    if backfill:
        again, cut_again = await run_batch(backfill)
        results.extend(again)
        await record_deferrals(
            session_factory,
            user_id=user_id,
            source_ids=cut_again,
            now=now(),
            allow_backfill=False,
        )
    return results
