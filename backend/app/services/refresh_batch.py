"""One refresh's fetch batches: run sources with bounded concurrency, defer what the deadline cut.

Split from `refresh.py` when it hit its recorded budget; the caller keeps the due-source
selection and this module owns the per-source transaction, the deadline wait, and the
priority backfill (ADR-0091 am. 03/04): a deferral past the source's own retention window is
re-attempted once in this refresh, and a backfill cut again is bounded inside the window.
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
from app.services.ingest import run_ingest
from app.services.ingest_result import IngestResult
from app.services.refresh_defer import record_deferrals
from app.services.refresh_wait import TaskWait, wait_for_sources
from thedailytea_sdk.sdk import RenderedPage

logger = logging.getLogger("app.refresh")

REFRESH_SOURCE_CONCURRENCY = 8


async def run_batch(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    user_id: uuid.UUID,
    source_ids: list[uuid.UUID],
    plugins: Mapping[str, LoadedPlugin],
    http: httpx.AsyncClient,
    deadline_s: float,
    settle_after_s: float | None,
    now: Callable[[], dt.datetime],
    secrets_key: str | None,
    render: Callable[[str], Awaitable[RenderedPage]] | None,
    provider_apps: Mapping[str, ProviderApp] | None,
    on_source: Callable[[uuid.UUID, int, str], None] | None,
    on_stage: Callable[[uuid.UUID, str, int, str], None] | None,
    fence: tuple[int, str, int] | None,
    wait: TaskWait | None = None,
) -> tuple[list[IngestResult], list[uuid.UUID]]:
    """Fetch `source_ids` with bounded concurrency and one transaction each; return results."""
    deferred: list[uuid.UUID] = []
    semaphore = asyncio.Semaphore(min(REFRESH_SOURCE_CONCURRENCY, len(source_ids)))

    async def one(source_id: uuid.UUID) -> IngestResult | None:
        started = time.monotonic() if on_source is not None else 0.0
        outcome = "failed"
        try:
            async with semaphore, session_factory() as session:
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
                except Exception as exc:  # a database error on one source stays there
                    await session.rollback()
                    logger.warning("refresh source=%s error=%s", source_id, type(exc).__name__)
                    return None
        except asyncio.CancelledError:
            outcome = "deferred"
            deferred.append(source_id)
            raise
        finally:
            if on_source is not None:
                try:
                    on_source(source_id, round((time.monotonic() - started) * 1000), outcome)
                except Exception as exc:
                    logger.warning("source telemetry failed: %s", type(exc).__name__)

    tasks = [asyncio.create_task(one(source_id)) for source_id in source_ids]
    if not tasks:
        return [], []
    done = await wait_for_sources(
        tasks, deadline_s=deadline_s, settle_after_s=settle_after_s, wait=wait
    )
    return done, deferred


async def run_with_backfill(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    user_id: uuid.UUID,
    source_ids: list[uuid.UUID],
    plugins: Mapping[str, LoadedPlugin],
    http: httpx.AsyncClient,
    deadline_s: float,
    settle_after_s: float | None,
    now: Callable[[], dt.datetime],
    secrets_key: str | None,
    render: Callable[[str], Awaitable[RenderedPage]] | None,
    provider_apps: Mapping[str, ProviderApp] | None,
    on_source: Callable[[uuid.UUID, int, str], None] | None,
    on_stage: Callable[[uuid.UUID, str, int, str], None] | None,
    fence: tuple[int, str, int] | None,
    wait: TaskWait | None = None,
) -> list[IngestResult]:
    """Run the batches for one refresh, with one priority backfill for bounded deferrals."""
    params = {
        "user_id": user_id,
        "plugins": plugins,
        "http": http,
        "deadline_s": deadline_s,
        "settle_after_s": settle_after_s,
        "now": now,
        "secrets_key": secrets_key,
        "render": render,
        "provider_apps": provider_apps,
        "on_source": on_source,
        "on_stage": on_stage,
        "fence": fence,
        "wait": wait,
    }
    results, deferred = await run_batch(session_factory, source_ids=source_ids, **params)
    backfill = await record_deferrals(
        session_factory, user_id=user_id, source_ids=deferred, now=now()
    )
    if backfill:
        again, cut_again = await run_batch(session_factory, source_ids=backfill, **params)
        results.extend(again)
        await record_deferrals(
            session_factory,
            user_id=user_id,
            source_ids=cut_again,
            now=now(),
            allow_backfill=False,
        )
    return results
