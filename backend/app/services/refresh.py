"""Fetch a paper's sources: before a manual compose, and as scheduled ingest.

The compose job handler calls `refresh_profile_sources` before
`ComposeService.compose` when the trigger is `manual`, so an edition made on
demand includes posts published since the last fetch. Scheduled editions get
their fetches from the scheduler's lead-time `ingest` job instead
(docs/composition.md §1), which passes `fresh_since` to skip sources that
already fetched successfully inside the lead window.

Rules:

- **Bounded.** Every live source is fetched concurrently; the whole refresh
  stops at `deadline_s`. A source still running then is cancelled and the
  compose goes ahead with what the pool holds — a slow source degrades its
  own slot, never the edition (principle 4).
- **One transaction per source**, committed as soon as it finishes, so one
  source's database error cannot roll back another's items.
- **Never raises** for a source failure. The returned results say what
  happened; `source_runs` and `source_state` record it.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import uuid
from collections.abc import Awaitable, Callable, Mapping

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.connections import ProviderApp
from app.plugins.host import LoadedPlugin
from app.plugins.sdk import RenderedPage
from app.repositories.sources import LinkedSource, SourceRepository
from app.services.clock import utcnow
from app.services.ingest import IngestResult, run_ingest

logger = logging.getLogger("app.refresh")

DEFAULT_DEADLINE_S = 20.0


async def refresh_profile_sources(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    plugins: Mapping[str, LoadedPlugin],
    http: httpx.AsyncClient,
    deadline_s: float = DEFAULT_DEADLINE_S,
    now: Callable[[], dt.datetime] = utcnow,
    fresh_since: dt.datetime | None = None,
    secrets_key: str | None = None,
    render: Callable[[str], Awaitable[RenderedPage]] | None = None,
    provider_apps: Mapping[str, ProviderApp] | None = None,
) -> list[IngestResult]:
    """Ingest every enabled, unmuted source linked to the paper. See module doc.

    With `fresh_since`, a source whose latest run succeeded at or after it is
    already fresh and is skipped.
    """
    async with session_factory() as session:
        linked = await SourceRepository(session, user_id=user_id).list_for_profile(profile_id)

    def fresh(ls: LinkedSource) -> bool:
        return (
            fresh_since is not None
            and ls.last_run_status == "ok"
            and ls.last_run_at is not None
            and ls.last_run_at >= fresh_since
        )

    source_ids = [
        ls.source.id for ls in linked if ls.source.enabled and not ls.muted and not fresh(ls)
    ]

    async def one(source_id: uuid.UUID) -> IngestResult | None:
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
                )
                await session.commit()
                return result
            except Exception as exc:  # a database error on one source stays there
                await session.rollback()
                logger.warning("refresh source=%s error=%s", source_id, type(exc).__name__)
                return None

    tasks = [asyncio.create_task(one(source_id)) for source_id in source_ids]
    if not tasks:
        return []
    done, pending = await asyncio.wait(tasks, timeout=deadline_s)
    for task in pending:
        task.cancel()
    if pending:
        await asyncio.gather(*pending, return_exceptions=True)
        logger.info("refresh profile=%s: %d source(s) over the deadline", profile_id, len(pending))
    return [r for task in done if (r := task.result()) is not None]
