"""Worker liveness against the captured press-clock instant."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.job_failures import READER_ERRORS
from app.services.jobs import STALE_RUNNING_TIMEOUT

WORKER_ALIVE_WITHIN = timedelta(seconds=60)
FAILURE_WINDOW = timedelta(hours=24)


async def worker_is_alive(session: AsyncSession, *, now: datetime) -> bool:
    """Whether a worker has beaten recently at the captured instant.

    Used to decide whether waiting on the worker can possibly pay off.
    """
    row = await session.execute(
        text("SELECT EXISTS (SELECT 1 FROM worker_heartbeat WHERE last_beat_at > :since)"),
        {"since": now - WORKER_ALIVE_WITHIN},
    )
    return bool(row.scalar_one())


@dataclass(frozen=True)
class JobQueueHealth:
    as_of: datetime
    worker_alive: bool
    worker_last_beat_at: datetime | None
    pending_by_kind: dict[str, int]
    running_by_kind: dict[str, int]
    oldest_pending_age_seconds: float | None
    stale_running: int
    failed_24h_by_code: dict[str, int]
    dead_24h_by_code: dict[str, int]
    expired_job_requests: int


async def job_queue_health(
    session: AsyncSession,
    *,
    now: datetime,
    stale_after: timedelta = STALE_RUNNING_TIMEOUT,
) -> JobQueueHealth:
    last_beat = await session.scalar(text("SELECT max(last_beat_at) FROM worker_heartbeat"))
    worker_alive = last_beat is not None and last_beat > now - WORKER_ALIVE_WITHIN
    active_rows = await session.execute(
        text(
            "SELECT kind, state, count(*)::int FROM jobs"
            " WHERE state IN ('pending', 'running') GROUP BY kind, state"
        )
    )
    pending_by_kind: dict[str, int] = {}
    running_by_kind: dict[str, int] = {}
    for kind, state, count in active_rows.all():
        target = pending_by_kind if state == "pending" else running_by_kind
        target[str(kind)] = int(count)
    oldest_pending = await session.scalar(
        text("SELECT min(created_at) FROM jobs WHERE state = 'pending'")
    )
    age = max(0.0, (now - oldest_pending).total_seconds()) if oldest_pending is not None else None
    stale_running = await session.scalar(
        text("SELECT count(*) FROM jobs WHERE state = 'running' AND locked_at <= :cutoff"),
        {"cutoff": now - stale_after},
    )
    failure_rows = await session.execute(
        text(
            "SELECT state, error->>'code' AS code, count(*)::int FROM jobs"
            " WHERE state IN ('failed', 'dead') AND updated_at >= :since"
            " GROUP BY state, error->>'code'"
        ),
        {"since": now - FAILURE_WINDOW},
    )
    failed: dict[str, int] = {}
    dead: dict[str, int] = {}
    for state, code, count in failure_rows.all():
        safe_code = str(code) if isinstance(code, str) and code in READER_ERRORS else "other"
        target = failed if state == "failed" else dead if state == "dead" else None
        if target is not None:
            target[safe_code] = target.get(safe_code, 0) + int(count)
    expired = await session.scalar(
        text("SELECT count(*) FROM job_requests WHERE expires_at <= :now"), {"now": now}
    )
    return JobQueueHealth(
        as_of=now,
        worker_alive=worker_alive,
        worker_last_beat_at=last_beat,
        pending_by_kind=dict(sorted(pending_by_kind.items())),
        running_by_kind=dict(sorted(running_by_kind.items())),
        oldest_pending_age_seconds=age,
        stale_running=int(stale_running or 0),
        failed_24h_by_code=dict(sorted(failed.items())),
        dead_24h_by_code=dict(sorted(dead.items())),
        expired_job_requests=int(expired or 0),
    )
