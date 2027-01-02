"""Deadline deferral and due-source filtering (ADR-0091 am. 03; owner cancellation policy).

A source still fetching at its run's deadline is not silently cancelled: the deadline is a
**deferral** — `source_state.next_fetch_at = now + DEFER_AFTER_S` — and the source is
skipped until then. Only refused work (4xx, robots, SSRF; recorded on the run) or work
superseded by a newer attempt (the fence refuses its store) is dropped. Per-source commits
near the deadline mean items already stored stay stored. A source that finished keeps its
committed rows; the cut source's uncommitted run rolls back and the deferral retries it
after `DEFER_AFTER_S`.

**The deferral never outlives the source's own retention window.** A feed keeps a fixed depth
of items, and the span they cover (from the source's own stored item history) is the time an
item offered today stays offered. A planned next check past that window would lose the items
the cut run never stored, so it becomes a **priority backfill**: the source is due at once
(and re-attempted in the same refresh), and a backfill cut again is checked again inside the
window rather than 300 s later.
"""

from __future__ import annotations

import datetime as dt
import logging
import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.repositories.source_defer import SourceDeferRepository
from app.repositories.sources import LinkedSource
from thedailytea_sdk.story_pending import window_for_moments

logger = logging.getLogger("app.refresh")

#: How long a source over the run deadline waits before another attempt (NewsBlur's floor).
DEFER_AFTER_S = 300.0

#: The shortest gap between attempts when a backfill is cut again (a floor, not a wait).
MIN_BOUNDED_DELAY_S = 5.0


@dataclass(frozen=True)
class DeferralPlan:
    """When a cut source is next due, and why (`reason` is a closed code, never prose)."""

    next_check_at: dt.datetime
    delay_s: float
    reason: str  # deferred | backfill_priority | deferred_bounded

    @property
    def backfill(self) -> bool:
        """Whether the caller must re-attempt the source now instead of waiting."""
        return self.reason == "backfill_priority"


def deferral_plan(
    *,
    now: dt.datetime,
    delay_s: float,
    window_s: float | None,
    allow_backfill: bool = True,
) -> DeferralPlan:
    """Bound a deferral by `window_s`, the source's own retention window (seconds).

    Unknown window (`None`): the plain deferral, because nothing was observed to bound it.
    Inside the window: the plain deferral. Past the window: due now with priority backfill
    (`allow_backfill`), or — when a backfill was cut again — a delay inside the window.
    """
    if window_s is not None and window_s > 0 and delay_s >= window_s:
        if allow_backfill:
            return DeferralPlan(now, 0.0, "backfill_priority")
        bounded = max(MIN_BOUNDED_DELAY_S, min(delay_s, window_s / 2.0))
        return DeferralPlan(now + dt.timedelta(seconds=bounded), bounded, "deferred_bounded")
    return DeferralPlan(now + dt.timedelta(seconds=delay_s), delay_s, "deferred")


def _ordering_key(source: LinkedSource, now: dt.datetime) -> tuple[bool, dt.datetime, str]:
    """Oldest owed first: longest-unfetched source ahead of a fresh one, never-fetched last."""
    last = getattr(source, "last_success_at", None)
    return (last is None, last or now, getattr(source, "alias", ""))


def due_source_ids(
    linked: Sequence[LinkedSource],
    fresh_since: dt.datetime | None,
    *,
    now: dt.datetime,
    not_before: dict[uuid.UUID, dt.datetime],
) -> list[uuid.UUID]:
    """Enabled, unmuted sources neither fresh nor inside a deferral window, oldest owed first."""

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

    due = [source for source in linked if source.source.enabled and not source.muted]
    due = [source for source in due if not skip(source)]
    due.sort(key=lambda source: _ordering_key(source, now))
    return [source.source.id for source in due]


async def source_windows(
    repo: SourceDeferRepository, source_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, float | None]:
    """Each source's retention window in seconds from its stored item history, or `None`."""
    moments = await repo.recent_published(list(source_ids))
    windows: dict[uuid.UUID, float | None] = {}
    for source_id, dated in moments.items():
        window = window_for_moments(dated)
        windows[source_id] = window.total_seconds() if window is not None else None
    return windows


async def record_deferrals(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    user_id: uuid.UUID,
    source_ids: Sequence[uuid.UUID],
    now: dt.datetime,
    delay_s: float = DEFER_AFTER_S,
    allow_backfill: bool = True,
) -> list[uuid.UUID]:
    """Persist the next attempt for every source the deadline cut short.

    Returns the sources that must be backfilled now (their planned check would pass the
    source's own retention window); the caller re-attempts them once before the normal tick.
    """
    if not source_ids:
        return []
    backfill: list[uuid.UUID] = []
    async with session_factory() as session:
        repo = SourceDeferRepository(session, user_id=user_id)
        windows = await source_windows(repo, source_ids)
        for source_id in source_ids:
            plan = deferral_plan(
                now=now,
                delay_s=delay_s,
                window_s=windows.get(source_id),
                allow_backfill=allow_backfill,
            )
            await repo.set_next_fetch_at(source_id, plan.next_check_at)
            if plan.reason == "backfill_priority":
                backfill.append(source_id)
        await session.commit()
    logger.info(
        "refresh deferral: %d cut, %d priority backfill, %d deferred",
        len(source_ids),
        len(backfill),
        len(source_ids) - len(backfill),
    )
    return backfill
