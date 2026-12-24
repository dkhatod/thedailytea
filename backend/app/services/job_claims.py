"""Fair bounded job claims: one claim per user, least-recently-served first."""

from __future__ import annotations

import uuid
from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.job_retry import DEFAULT_RETRY_POLICY, RetryPolicy
from app.services.job_failures import error_json
from app.services.job_lifecycle import JobState, state_literal, transition

EXHAUSTED_REPAIR_BATCH = 100
CLAIM_BATCH_LIMIT = 4
CLAIM_PER_USER_LIMIT = 1


@dataclass(frozen=True)
class JobClaim:
    id: int
    attempt: int
    user_id: uuid.UUID | None = None
    kind: str | None = None
    payload: object = None


async def claim_batch(
    session: AsyncSession,
    *,
    worker: str,
    now: datetime,
    limit: int = CLAIM_BATCH_LIMIT,
    per_user_limit: int = CLAIM_PER_USER_LIMIT,
    exclude_users: Collection[uuid.UUID] = (),
    policy: RetryPolicy = DEFAULT_RETRY_POLICY,
) -> list[JobClaim]:
    """Claim up to `limit` due jobs fairly across users, bounding each user's in-flight set."""
    if limit < 1 or per_user_limit < 1:
        raise ValueError("claim limit and per-user limit must be positive")
    claim = transition(JobState.PENDING, JobState.RUNNING)
    exhausted = transition(JobState.PENDING, JobState.DEAD)
    running_literal = state_literal(JobState.RUNNING)
    deadline_cutoff = now - policy.deadline
    await session.execute(text("SELECT pg_advisory_xact_lock(hashtext('dailytea.jobs.claim'))"))
    await session.execute(
        text(
            "UPDATE jobs SET state = :dead, locked_by = NULL, locked_at = NULL,"  # noqa: S608
            " error = CASE WHEN attempts >= max_attempts"
            " THEN COALESCE(error, CAST(:exhausted_error AS jsonb))"
            " ELSE CAST(:deadline_error AS jsonb) END"
            " WHERE id IN ("
            " SELECT id FROM jobs WHERE state = "
            + exhausted.source_literal
            + " AND user_id IS NOT NULL"
            " AND (attempts >= max_attempts OR created_at <= :deadline_cutoff)"
            " ORDER BY id LIMIT :batch FOR UPDATE SKIP LOCKED)"
        ),
        {
            "dead": exhausted.destination.value,
            "exhausted_error": error_json("attempts_exhausted"),
            "deadline_error": error_json("deadline_exceeded"),
            "deadline_cutoff": deadline_cutoff,
            "batch": EXHAUSTED_REPAIR_BATCH,
        },
    )
    row = await session.execute(
        text(
            f"""WITH busy AS (
                SELECT user_id FROM jobs
                WHERE state = {running_literal} AND user_id IS NOT NULL
                GROUP BY user_id HAVING count(*) >= :per_user_limit
              ),
              due AS (
                SELECT DISTINCT ON (j.user_id)
                  j.id, j.run_at, j.user_id
                FROM jobs j
                WHERE j.state = {claim.source_literal}
                  AND j.run_at <= :now
                  AND j.attempts < j.max_attempts
                  AND j.created_at > :deadline_cutoff
                  AND j.user_id IS NOT NULL
                  AND NOT (j.user_id = ANY(CAST(:exclude_users AS uuid[])))
                  AND NOT EXISTS (SELECT 1 FROM busy b WHERE b.user_id = j.user_id)
                ORDER BY j.user_id, j.run_at, j.id
              ),
              seen AS (
                SELECT d.user_id,
                  (SELECT max(a.updated_at) FROM jobs a
                    WHERE a.user_id = d.user_id AND a.state <> {claim.source_literal}) AS last_seen
                FROM (SELECT DISTINCT user_id FROM due) d
              ),
              picked AS (
                SELECT j.id, s.last_seen, d.user_id, d.run_at
                FROM due d
                JOIN seen s ON s.user_id = d.user_id
                JOIN jobs j ON j.id = d.id
                ORDER BY s.last_seen ASC NULLS FIRST, d.user_id, d.run_at, j.id
                LIMIT :limit
                FOR UPDATE OF j SKIP LOCKED
              )
              UPDATE jobs SET state = :running, locked_by = :w, locked_at = :now,
                attempts = attempts + 1
              WHERE id IN (SELECT id FROM picked)
              RETURNING id, user_id, kind, payload, attempts"""  # noqa: S608
        ),
        {
            "w": worker,
            "now": now,
            "deadline_cutoff": deadline_cutoff,
            "running": claim.destination.value,
            "per_user_limit": per_user_limit,
            "limit": limit,
            "exclude_users": list(exclude_users),
        },
    )
    return [
        JobClaim(
            id=int(job_id),
            attempt=int(attempts),
            user_id=claimed_user,
            kind=kind,
            payload=payload,
        )
        for job_id, claimed_user, kind, payload, attempts in row.all()
    ]
