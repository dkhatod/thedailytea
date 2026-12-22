"""The worker's fetch steps: when a press refreshes, the refresh itself, and the client.

Split out of `worker.py` to hold its size budget as the manual press gained the
pool-as-it-stands rule (ADR-0009 am. 01) and the deadline became a deferral.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from datetime import datetime
from typing import TYPE_CHECKING

import httpx2 as httpx
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.connections import ProviderApp
from app.plugins.host import LoadedPlugin

if TYPE_CHECKING:
    from app.fetch.render import RenderService

logger = logging.getLogger("app.worker")


def refreshes_before_compose(*, trigger: str, first_edition: bool, pool_empty: bool) -> bool:
    """The exact rule (ADR-0009 am. 01; docs/user-flows.md §2a).

    A manual press refreshes **before** composing iff the paper's pool is empty (an
    empty edition must never print) or the job is a first edition (which carries the
    longer 300 s cold-pool budget). A manual press on a non-empty pool composes the pool
    as it stands and queues a background `ingest` job to finish the refresh; the edition
    names sources with queued/owed work in `frozen_sources`. Scheduled and catch-up
    composes never refresh: their ingest job ran a lead time earlier.

    The 2026-12-02 narrowing skipped refresh on every manual press and printed empty
    editions with no stated failure; the empty-pool guard keeps both promises at once.
    """
    return trigger == "manual" and (pool_empty or first_edition)


async def _refresh(
    session_factory: async_sessionmaker,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    plugins: Mapping[str, LoadedPlugin] | None,
    http: httpx.AsyncClient | None,
    fresh_since: datetime | None,
    secrets_key: str | None,
    render: RenderService | None = None,
    provider_apps: Mapping[str, ProviderApp] | None = None,
    *,
    first_edition: bool = False,
    on_source: Callable[[uuid.UUID, int, str], None] | None = None,
    on_stage: Callable[[uuid.UUID, str, int, str], None] | None = None,
    fence: tuple[int, str, int] | None = None,
) -> None:
    from app.services.refresh import (
        DEFAULT_DEADLINE_S,
        FIRST_EDITION_DEADLINE_S,
        refresh_profile_sources,
    )

    if plugins is None:
        return
    async with _fetch_client(http) as client:
        await refresh_profile_sources(
            session_factory,
            user_id=user_id,
            profile_id=profile_id,
            plugins=plugins,
            http=client,
            deadline_s=FIRST_EDITION_DEADLINE_S if first_edition else DEFAULT_DEADLINE_S,
            # A first edition waits for every source, so it must state no grace period: the
            # grace ends the wait just after the FASTEST source lands, which is what printed a
            # one-story paper with an empty frame on a fresh account (2026-12-02).
            settle_after_s=None,
            fresh_since=fresh_since,
            secrets_key=secrets_key,
            render=render.render if render else None,
            provider_apps=provider_apps,
            on_source=on_source,
            on_stage=on_stage,
            fence=fence,
        )


async def _fetch_one(
    session_factory: async_sessionmaker,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    plugins: Mapping[str, LoadedPlugin] | None,
    http: httpx.AsyncClient | None,
    secrets_key: str | None,
    render: RenderService | None = None,
    provider_apps: Mapping[str, ProviderApp] | None = None,
    fence: tuple[int, str, int] | None = None,
    on_source: Callable[[uuid.UUID, int, str], None] | None = None,
    on_stage: Callable[[uuid.UUID, str, int, str], None] | None = None,
) -> None:
    """Fetch one source now ("Fetch now"). It writes a run row and health; no edition."""
    from app.services.ingest import run_ingest

    if plugins is None:
        return
    started = time.monotonic() if on_source is not None else 0.0
    outcome = "failed"
    async with _fetch_client(http) as client, session_factory() as session:
        try:
            result = await run_ingest(
                session,
                user_id=user_id,
                source_id=source_id,
                plugins=plugins,
                http=client,
                secrets_key=secrets_key,
                render=render.render if render else None,
                provider_apps=provider_apps,
                on_stage=(
                    (lambda stage, duration, status: on_stage(source_id, stage, duration, status))
                    if on_stage is not None
                    else None
                ),
                fence=fence,
            )
            await session.commit()
            outcome = result.status
        except asyncio.CancelledError:
            outcome = "cancelled"
            raise
        except Exception as exc:  # a database error on this source stays here
            await session.rollback()
            logger.warning("fetch source=%s error=%s", source_id, type(exc).__name__)
        finally:
            if on_source is not None:
                try:
                    on_source(source_id, round((time.monotonic() - started) * 1000), outcome)
                except Exception as exc:
                    logger.warning("source telemetry failed: %s", type(exc).__name__)


@asynccontextmanager
async def _fetch_client(http: httpx.AsyncClient | None) -> AsyncIterator[httpx.AsyncClient]:
    """The caller's client, or a fresh fetch-layer client closed afterwards."""
    if http is not None:
        yield http
        return
    from app.fetch import build_client

    async with build_client() as client:
        yield client
