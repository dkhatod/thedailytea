from __future__ import annotations

import json
import uuid
from collections.abc import Mapping
from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.job_error_contract import error_payload
from app.core.job_retry import (
    DEFAULT_RETRY_POLICY,
    RetryAction,
    RetryPolicy,
    UniformSource,
    retry_decision,
)
from app.services.job_failures import error_json
from app.services.job_lifecycle import JobState, transition

STALE_RUNNING_TIMEOUT = timedelta(minutes=15)
STALE_REAP_BATCH = 1000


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
    policy: RetryPolicy = DEFAULT_RETRY_POLICY,
    rng: UniformSource | None = None,
) -> bool:
    found = await session.execute(
        text(
            "SELECT attempts, max_attempts, created_at FROM jobs"
            " WHERE id = :id AND user_id = :u AND state = :running"
            " AND locked_by = :w AND attempts = :attempt FOR UPDATE"
        ),
        {
            "id": job_id,
            "w": worker,
            "u": user_id,
            "attempt": attempt,
            "running": JobState.RUNNING.value,
        },
    )
    record = found.mappings().first()
    if record is None:
        return False
    run_at: datetime | None = None
    if ok:
        destination = JobState.SUCCEEDED
    else:
        decision = retry_decision(
            error_payload(error),
            attempts=int(record["attempts"]),
            max_attempts=int(record["max_attempts"]),
            created_at=record["created_at"],
            now=now,
            policy=policy,
            rng=rng,
        )
        if decision.action is RetryAction.PERMANENT:
            destination = JobState.FAILED
        elif decision.action is RetryAction.RETRY:
            destination = JobState.PENDING
            run_at = decision.run_at
        else:
            destination = JobState.DEAD
    edge = transition(JobState.RUNNING, destination)
    row = await session.execute(
        text(
            "UPDATE jobs SET state = :state, error = CAST(:error AS jsonb), result = :result,"
            " locked_by = NULL, locked_at = NULL,"
            " run_at = COALESCE(CAST(:run_at AS timestamptz), run_at)"
            " WHERE id = :id AND user_id = :u AND state = :running"
            " AND locked_by = :w AND attempts = :attempt RETURNING id"
        ),
        {
            "state": edge.destination.value,
            "running": edge.source.value,
            "error": error_json(error) if not ok else None,
            "result": json.dumps(result) if result is not None else None,
            "run_at": run_at,
            "id": job_id,
            "w": worker,
            "u": user_id,
            "attempt": attempt,
        },
    )
    return row.scalar_one_or_none() is not None


async def reap_stale_running(
    session: AsyncSession,
    *,
    now: datetime,
    stale_after: timedelta = STALE_RUNNING_TIMEOUT,
    policy: RetryPolicy = DEFAULT_RETRY_POLICY,
    rng: UniformSource | None = None,
) -> list[int]:
    running = JobState.RUNNING.value
    rows = await session.execute(
        text(
            "SELECT id, attempts, max_attempts, created_at FROM jobs"
            " WHERE state = :running AND locked_at <= :cutoff"
            " ORDER BY locked_at, id LIMIT :batch FOR UPDATE SKIP LOCKED"
        ),
        {"running": running, "cutoff": now - stale_after, "batch": STALE_REAP_BATCH},
    )
    affected: list[int] = []
    for row in rows.mappings().all():
        decision = retry_decision(
            "stale_running",
            attempts=int(row["attempts"]),
            max_attempts=int(row["max_attempts"]),
            created_at=row["created_at"],
            now=now,
            policy=policy,
            rng=rng,
        )
        destination = JobState.PENDING if decision.action is RetryAction.RETRY else JobState.DEAD
        edge = transition(JobState.RUNNING, destination)
        await session.execute(
            text(
                "UPDATE jobs SET state = :state, locked_by = NULL, locked_at = NULL,"
                " error = CAST(:error AS jsonb),"
                " run_at = COALESCE(CAST(:run_at AS timestamptz), run_at)"
                " WHERE id = :id"
            ),
            {
                "state": edge.destination.value,
                "error": error_json("stale_running"),
                "run_at": decision.run_at,
                "id": int(row["id"]),
            },
        )
        affected.append(int(row["id"]))
    return affected
