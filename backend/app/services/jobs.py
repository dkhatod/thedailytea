"""Job queue operations (docs/schema.md §3.5; TASK-DK0003).

Queue operations, all scoped by `user_id` (docs/data-model.md invariants); claims live
in `app.services.job_claims`.

- `enqueue` (and `enqueue_compose`) — idempotent per dedupe key: the partial unique index
  `jobs_dedupe_active_uq` allows at most one active (pending/running) job per
  key, and the `ON CONFLICT` branch returns the existing job instead of
  failing.
- `finish_job` — terminal state plus, on failure, an error *code* (never
  prose; §13: no content logging).
- `reap_stale_running` — a worker that died mid-job leaves its job `running`;
  past the timeout the job goes back to `pending` (counting the attempt) or
  `dead` at `max_attempts`.

None of these commit: the caller owns the transaction (the worker commits the
claim before running the job, so a crash leaves a recoverable `running` row).
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Mapping
from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.job_enqueue import COMPOSE as COMPOSE
from app.services.job_enqueue import INGEST as INGEST
from app.services.job_enqueue import enqueue as enqueue
from app.services.job_enqueue import enqueue_compose as enqueue_compose
from app.services.job_failures import error_json
from app.services.job_lifecycle import JobState, transition

# A compose that holds the profile lock this long is stuck, not slow.
STALE_RUNNING_TIMEOUT = timedelta(minutes=15)
# Bound recovery work; other workers can process other unlocked rows.
STALE_REAP_BATCH = 1000


async def job_state(session: AsyncSession, job_id: int, *, user_id: uuid.UUID) -> str | None:
    """A job's state, or `None` if it is not this user's."""
    row = await session.execute(
        text("SELECT state FROM jobs WHERE id = :id AND user_id = :u"),
        {"id": job_id, "u": user_id},
    )
    return row.scalar_one_or_none()


async def finish_job(
    session: AsyncSession,
    job_id: int,
    *,
    ok: bool,
    worker: str,
    user_id: uuid.UUID,
    attempt: int,
    now: datetime,
    error: str | Mapping[str, object] | None = None,
    result: dict[str, object] | None = None,
) -> bool:
    """Finish only the specific, still-running claim. Return whether it won."""
    destination = JobState.SUCCEEDED if ok else JobState.FAILED
    edge = transition(JobState.RUNNING, destination)
    row = await session.execute(
        text(
            "UPDATE jobs SET state = :state, error = CAST(:error AS jsonb), result = :result,"
            " locked_by = NULL, locked_at = NULL"
            " WHERE id = :id AND user_id = :u AND state = :running"
            " AND locked_by = :w AND attempts = :attempt RETURNING id"
        ),
        {
            "state": edge.destination.value,
            "running": edge.source.value,
            "error": error_json(error),
            "result": json.dumps(result) if result is not None else None,
            "id": job_id,
            "w": worker,
            "u": user_id,
            "attempt": attempt,
        },
    )
    return row.scalar_one_or_none() is not None


async def reap_stale_running(
    session: AsyncSession, *, now: datetime, stale_after: timedelta = STALE_RUNNING_TIMEOUT
) -> list[int]:
    """Re-queue (or kill) jobs whose worker died. Returns the affected ids."""
    exhausted = transition(JobState.RUNNING, JobState.DEAD)
    retry = transition(JobState.RUNNING, JobState.PENDING)
    row = await session.execute(
        text(
            "UPDATE jobs SET"  # noqa: S608
            " state = CASE WHEN attempts >= max_attempts THEN :dead ELSE :pending END,"
            " locked_by = NULL, locked_at = NULL, error = CAST(:error AS jsonb)"
            " WHERE id IN (SELECT id FROM jobs"
            f" WHERE state = {retry.source_literal} AND locked_at <= :cutoff"
            " ORDER BY locked_at, id LIMIT :batch FOR UPDATE SKIP LOCKED)"
            " RETURNING id"
        ),
        {
            "cutoff": now - stale_after,
            "batch": STALE_REAP_BATCH,
            "dead": exhausted.destination.value,
            "pending": retry.destination.value,
            "error": error_json("stale_running"),
        },
    )
    return [int(i) for i in row.scalars().all()]
