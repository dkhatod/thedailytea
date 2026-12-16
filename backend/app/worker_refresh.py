"""Worker adapters for fetching sources: the paper refresh and one-source fetch.

Split out of `app/worker.py` so the job loop and its telemetry seams stay
under their size budget. Both adapters take the same optional `on_source` and
`on_stage` callbacks, so an ingest job records the same source/fetch/store
spans whether the scheduler refreshed a paper or fetched one source.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from datetime import datetime

import httpx
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.connections import ProviderApp
from app.fetch import build_client
from app.fetch.render import RenderService
from app.plugins.host import LoadedPlugin

logger = logging.getLogger("app.worker")


@asynccontextmanager
async def _fetch_client(http: httpx.AsyncClient | None) -> AsyncIterator[httpx.AsyncClient]:
    """The caller's client, or a fresh fetch-layer client closed afterwards."""
    if http is not None:
        yield http
        return
    async with build_client() as client:
        yield client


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
    started = time.monotonic()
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
