"""Fetch a paper's sources before a manual compose ("generate now").

**Integration point for TASK-DK0003.** The compose job handler calls
`refresh_profile_sources` before `ComposeService.compose` when the trigger is
`manual`, so an edition made on demand includes posts published since the last
fetch. Scheduled editions get their fetches from the scheduler's lead-time
ingest instead (docs/composition.md §1).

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
from collections.abc import Callable, Mapping

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.plugins.host import LoadedPlugin
from app.repositories.sources import SourceRepository
from app.services.ingest import IngestResult, run_ingest

logger = logging.getLogger("app.refresh")

DEFAULT_DEADLINE_S = 20.0


def _utcnow() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


async def refresh_profile_sources(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    plugins: Mapping[str, LoadedPlugin],
    http: httpx.AsyncClient,
    deadline_s: float = DEFAULT_DEADLINE_S,
    now: Callable[[], dt.datetime] = _utcnow,
    secrets_key: str | None = None,
) -> list[IngestResult]:
    """Ingest every enabled, unmuted source linked to the paper. See module doc."""
    async with session_factory() as session:
        linked = await SourceRepository(session, user_id=user_id).list_for_profile(profile_id)
    source_ids = [ls.source.id for ls in linked if ls.source.enabled and not ls.muted]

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
