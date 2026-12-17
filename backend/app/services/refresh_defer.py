"""Deadline deferral and due-source filtering (ADR-0091 am. 03; owner cancellation policy).

A source still fetching at its run's deadline is not silently cancelled: the deadline is a
**deferral** — `source_state.next_fetch_at = now + DEFER_AFTER_S` — and the source is
skipped until then. Only refused work (4xx, robots, SSRF; recorded on the run) or work
superseded by a newer attempt (the fence refuses its store) is dropped. A source that
finished keeps its committed rows; the cut source's uncommitted run rolls back and the
deferral retries it after `DEFER_AFTER_S`.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.repositories.source_defer import SourceDeferRepository
from app.repositories.sources import LinkedSource

#: How long a source over the run deadline waits before another attempt (NewsBlur's floor).
DEFER_AFTER_S = 300.0


def due_source_ids(
    linked: Sequence[LinkedSource],
    fresh_since: dt.datetime | None,
    *,
    now: dt.datetime,
    not_before: dict[uuid.UUID, dt.datetime],
) -> list[uuid.UUID]:
    """Enabled, unmuted sources that are neither fresh nor inside a deferral window."""

    def skip(source: LinkedSource) -> bool:
        if (
            fresh_since is not None
            and source.last_run_status == "ok"
            and source.last_run_at is not None
            and source.last_run_at >= fresh_since
        ):
            return True
        until = not_before.get(source.source.id)
        return until is not None and until > now

    return [
        source.source.id
        for source in linked
        if source.source.enabled and not source.muted and not skip(source)
    ]


async def record_deferrals(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    user_id: uuid.UUID,
    source_ids: Sequence[uuid.UUID],
    now: dt.datetime,
    delay_s: float = DEFER_AFTER_S,
) -> None:
    """Persist the next attempt for every source the deadline cut short."""
    if not source_ids:
        return
    when = now + dt.timedelta(seconds=delay_s)
    async with session_factory() as session:
        repo = SourceDeferRepository(session, user_id=user_id)
        for source_id in source_ids:
            await repo.set_next_fetch_at(source_id, when)
        await session.commit()
