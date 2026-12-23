"""Job queue operations (docs/schema.md §3.5; TASK-DK0003).

All operations are scoped by `user_id`. `enqueue` coalesces active jobs through
the partial unique index `jobs_dedupe_active_uq`; `claim_next` locks the oldest
due pending job with `FOR UPDATE SKIP LOCKED`; `finish_job` finishes only the
specific still-running claim; `reap_stale_running` re-queues or kills jobs whose
worker died. None of these commit: the caller owns the transaction.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.job_keys import dedupe_key
from app.services.job_failures import error_json
from app.services.job_lifecycle import JobState, active_state_literals, transition

# A compose that holds the profile lock this long is stuck, not slow.
STALE_RUNNING_TIMEOUT = timedelta(minutes=15)
# Bound recovery work; other workers can process other unlocked rows.
EXHAUSTED_REPAIR_BATCH = 100
STALE_REAP_BATCH = 1000


# why: compose builds an edition; ingest fetches sources a lead time before · ADR-0088
COMPOSE = "compose"
INGEST = "ingest"


async def enqueue_row(
    session: AsyncSession,
    *,
    kind: str,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    slot: str,
    run_at: datetime,
    payload: dict[str, object] | None = None,
) -> tuple[int, bool]:
    """Enqueue `kind` for a paper's slot; return (id, whether a new row was created)."""
    row = await session.execute(
        text(
            "INSERT INTO jobs (kind, payload, state, run_at, user_id, dedupe_key)"  # noqa: S608
            " VALUES (:kind, :payload, :pending, :run_at, :u, :key)"
            " ON CONFLICT (dedupe_key)"
            f" WHERE (state IN ({active_state_literals()}) AND dedupe_key IS NOT NULL)"
            " DO UPDATE SET updated_at = EXCLUDED.updated_at"
            " RETURNING id, (xmax = 0) AS inserted"
        ),
        {
            "kind": kind,
            "pending": JobState.PENDING.value,
            "payload": json.dumps({"profile_id": str(profile_id), **(payload or {})}),
            "run_at": run_at,
            "u": user_id,
            "key": dedupe_key(kind, user_id, profile_id, slot),
        },
    )
    job_id, inserted = row.one()
    return int(job_id), bool(inserted)


async def enqueue(
    session: AsyncSession,
    *,
    kind: str,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    slot: str,
    run_at: datetime,
    payload: dict[str, object] | None = None,
) -> int:
    """Enqueue a `kind` job for a paper's slot, or return the active one for its key."""
    job_id, _ = await enqueue_row(
        session,
        kind=kind,
        user_id=user_id,
        profile_id=profile_id,
        slot=slot,
        run_at=run_at,
        payload=payload,
    )
    return job_id


async def enqueue_compose_row(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    slot: str,
    now: datetime,
) -> tuple[int, bool]:
    """Enqueue a manual compose, returning (id, created) for replay status."""
    return await enqueue_row(
        session,
        kind=COMPOSE,
        user_id=user_id,
        profile_id=profile_id,
        slot=slot,
        run_at=now,
        payload={"trigger": "manual", **({"first_edition": True} if slot == "onboarding" else {})},
    )


async def enqueue_compose(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    slot: str,
    now: datetime,
) -> int:
    """Enqueue a manual compose job, or return the active one for this key."""
    job_id, _ = await enqueue_compose_row(
        session, user_id=user_id, profile_id=profile_id, slot=slot, now=now
    )
    return job_id


async def job_state(session: AsyncSession, job_id: int, *, user_id: uuid.UUID) -> str | None:
    """A job's state, or `None` if it is not this user's."""
    row = await session.execute(
        text("SELECT state FROM jobs WHERE id = :id AND user_id = :u"),
        {"id": job_id, "u": user_id},
    )
    return row.scalar_one_or_none()


@dataclass(frozen=True)
class JobClaim:
    id: int
    attempt: int


async def claim_next(
    session: AsyncSession, *, user_id: uuid.UUID, worker: str, now: datetime
) -> JobClaim | None:
    """Claim this user's oldest due pending job, or `None`."""
    exhausted = transition(JobState.PENDING, JobState.DEAD)
    # Fixed state predicates let PostgreSQL use partial indexes even with
    # generic prepared plans. The literal comes from the validated transition.
    await session.execute(
        text(
            "UPDATE jobs SET state = :dead, locked_by = NULL, locked_at = NULL,"  # noqa: S608
            " error = CAST(:error AS jsonb) WHERE id IN ("
            f" SELECT id FROM jobs WHERE user_id = :u AND state = {exhausted.source_literal}"
            " AND attempts >= max_attempts ORDER BY id"
            " LIMIT :batch FOR UPDATE SKIP LOCKED)"
        ),
        {
            "dead": exhausted.destination.value,
            "error": error_json("attempts_exhausted"),
            "u": user_id,
            "batch": EXHAUSTED_REPAIR_BATCH,
        },
    )
    claim = transition(JobState.PENDING, JobState.RUNNING)
    row = await session.execute(
        text(
            "UPDATE jobs SET state = :running, locked_by = :w, locked_at = :now,"  # noqa: S608
            " attempts = attempts + 1"
            " WHERE id = ("
            "   SELECT id FROM jobs"
            f"   WHERE user_id = :u AND state = {claim.source_literal} AND run_at <= :now"
            "   AND attempts < max_attempts"
            "   ORDER BY run_at, id LIMIT 1 FOR UPDATE SKIP LOCKED"
            " ) RETURNING id, attempts"
        ),
        {
            "w": worker,
            "now": now,
            "u": user_id,
            "running": claim.destination.value,
        },
    )
    claimed = row.one_or_none()
    if claimed is None:
        return None
    job_id, attempts = claimed
    return JobClaim(id=int(job_id), attempt=int(attempts))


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
