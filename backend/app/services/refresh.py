"""Fetch a paper's sources: before a manual compose, and as scheduled ingest.

Two callers. A **first edition** refreshes before `ComposeService.compose` (the reader has just
chosen the sources and the pool is empty). Every other compose prints the pool as it stands: the
scheduler's `ingest` job already fetched at slot - lead (`fresh_since` skips sources fetched in
that window), and a reader who wants one source now fetches it from its own screen. Refreshing on
every manual compose re-fetched all sources and cancelled them at the deadline — 20 s per compose,
measured 2026-12-02 (docs/composition-engine.md).

Rules:

- **Bounded, and the deadline defers.** Live sources are fetched with bounded
  concurrency until `deadline_s`; a source cut short writes `next_fetch_at = now +
  DEFER_AFTER_S` and is owed until then — never a silent cancel (`refresh_defer`). A
  refused source states its reason on its run, never the edition (principle 4).
- **One transaction per source**, committed as soon as it finishes, so one
  source's database error cannot roll back another's items.
- **Never raises** for a source failure. The returned results say what
  happened; `source_runs` and `source_state` record it.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Awaitable, Callable, Mapping

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.connections import ProviderApp
from app.plugins.host import LoadedPlugin
from app.repositories.source_defer import SourceDeferRepository
from app.repositories.sources import SourceRepository
from app.services.clock import utcnow
from app.services.ingest_result import IngestResult
from app.services.refresh_batch import run_with_backfill
from app.services.refresh_defer import due_source_ids
from app.services.refresh_wait import TaskWait
from thedailytea_sdk.sdk import RenderedPage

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
    wait: TaskWait | None = None,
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
    if not source_ids:
        return []
    return await run_with_backfill(
        session_factory,
        user_id=user_id,
        source_ids=source_ids,
        plugins=plugins,
        http=http,
        deadline_s=deadline_s,
        settle_after_s=settle_after_s,
        wait=wait,
        now=now,
        secrets_key=secrets_key,
        render=render,
        provider_apps=provider_apps,
        on_source=on_source,
        on_stage=on_stage,
        fence=fence,
    )
