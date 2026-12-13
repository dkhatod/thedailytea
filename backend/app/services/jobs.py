"""Job queue operations (docs/schema.md §3.5; TASK-DK0003).

Four operations, all scoped by `user_id` (docs/data-model.md invariants):

- `enqueue` (and `enqueue_compose`) — idempotent per dedupe key: the partial unique index
  `jobs_dedupe_active_uq` allows at most one active (pending/running) job per
  key, and the `ON CONFLICT` branch returns the existing job instead of
  failing.
- `claim_next` — `FOR UPDATE SKIP LOCKED`: a worker locks the oldest pending
  job for its user and flips it to running in the same statement, so two
  workers claiming at the same instant get different jobs (or one gets none).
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
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TypedDict

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.job_keys import dedupe_key
from app.services.job_lifecycle import JobState, active_state_literals, transition

# A compose that holds the profile lock this long is stuck, not slow.
STALE_RUNNING_TIMEOUT = timedelta(minutes=15)
# Bound recovery work; other workers can process other unlocked rows.
EXHAUSTED_REPAIR_BATCH = 100
STALE_REAP_BATCH = 1000


# Job kinds. `compose` builds an edition; `ingest` fetches a paper's sources a
# lead time before its scheduled compose (docs/composition.md §1).
COMPOSE = "compose"
INGEST = "ingest"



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
    row = await session.execute(
        text(
            "INSERT INTO jobs (kind, payload, state, run_at, user_id, dedupe_key)"  # noqa: S608
            " VALUES (:kind, :payload, :pending, :run_at, :u, :key)"
            " ON CONFLICT (dedupe_key)"
            f" WHERE (state IN ({active_state_literals()}) AND dedupe_key IS NOT NULL)"
            " DO UPDATE SET updated_at = EXCLUDED.updated_at"
            " RETURNING id"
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
    return int(row.scalar_one())


async def enqueue_compose(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    slot: str,
    now: datetime,
) -> int:
    """Enqueue a manual compose job, or return the active one for this key."""
    return await enqueue(
        session,
        kind=COMPOSE,
        user_id=user_id,
        profile_id=profile_id,
        slot=slot,
        run_at=now,
        payload={"trigger": "manual", **({"first_edition": True} if slot == "onboarding" else {})},
    )


#: The job errors a reader may see, by code; anything else stays internal.
_READER_ERRORS = frozenset(
    {"compose_failed", "bad_payload", "stale_running", "edition_page_limit", "curated-failed"}
)


class FailedPaperJob(TypedDict):
    id: int
    profile_id: uuid.UUID
    status: str
    error: str | None
    updated_at: datetime


async def recent_failed_paper_jobs(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    limit: int,
    profile_id: uuid.UUID | None = None,
    unresolved: bool = False,
    error_code: str | None = None,
) -> list[FailedPaperJob]:
    """Return only this user's failed compose jobs for papers they still own."""
    rows = await session.execute(
        text(
            "SELECT j.id, p.id AS profile_id, j.state AS status,"
            " j.last_error AS error, j.updated_at"
            " FROM jobs j JOIN profiles p ON p.id::text = j.payload->>'profile_id'"
            " AND p.user_id = :u WHERE j.user_id = :u AND j.kind = 'compose'"
            " AND j.state IN (:failed, :dead)"
            " AND (CAST(:profile_id AS uuid) IS NULL OR p.id = CAST(:profile_id AS uuid))"
            " AND (CAST(:error_code AS text) IS NULL OR j.last_error = CAST(:error_code AS text))"
            " AND (NOT :unresolved OR NOT EXISTS ("
            " SELECT 1 FROM jobs s WHERE s.user_id = :u AND s.kind = 'compose'"
            " AND s.payload->>'profile_id' = p.id::text AND s.state = :succeeded"
            " AND (s.updated_at, s.id) > (j.updated_at, j.id)))"
            " ORDER BY j.updated_at DESC, j.id DESC LIMIT :limit"
        ),
        {
            "u": user_id,
            "failed": JobState.FAILED.value,
            "dead": JobState.DEAD.value,
            "succeeded": JobState.SUCCEEDED.value,
            "limit": limit,
            "profile_id": profile_id,
            "unresolved": unresolved,
            "error_code": error_code,
        },
    )
    return [
        FailedPaperJob(
            id=row["id"],
            profile_id=row["profile_id"],
            status=row["status"],
            error=row["error"] if row["error"] in _READER_ERRORS else None,
            updated_at=row["updated_at"],
        )
        for row in rows.mappings()
    ]


WORKER_ALIVE_WITHIN = timedelta(seconds=60)


async def worker_is_alive(session: AsyncSession) -> bool:
    """Whether a worker has beaten recently (it beats every 15 seconds).

    Used to decide whether waiting on the worker can possibly pay off.
    """
    row = await session.execute(
        text("SELECT EXISTS (SELECT 1 FROM worker_heartbeat WHERE last_beat_at > :since)"),
        {"since": datetime.now(UTC) - WORKER_ALIVE_WITHIN},
    )
    return bool(row.scalar_one())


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
            " last_error = 'attempts_exhausted' WHERE id IN ("
            f" SELECT id FROM jobs WHERE user_id = :u AND state = {exhausted.source_literal}"
            " AND attempts >= max_attempts ORDER BY id"
            " LIMIT :batch FOR UPDATE SKIP LOCKED)"
        ),
        {
            "dead": exhausted.destination.value,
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
    error: str | None = None,
    result: dict[str, object] | None = None,
) -> bool:
    """Finish only the specific, still-running claim. Return whether it won."""
    destination = JobState.SUCCEEDED if ok else JobState.FAILED
    edge = transition(JobState.RUNNING, destination)
    row = await session.execute(
        text(
            "UPDATE jobs SET state = :state, last_error = :error, result = :result,"
            " locked_by = NULL, locked_at = NULL"
            " WHERE id = :id AND user_id = :u AND state = :running"
            " AND locked_by = :w AND attempts = :attempt RETURNING id"
        ),
        {
            "state": edge.destination.value,
            "running": edge.source.value,
            "error": error,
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
            " locked_by = NULL, locked_at = NULL, last_error = 'stale_running'"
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
        },
    )
    return [int(i) for i in row.scalars().all()]
