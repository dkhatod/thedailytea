"""Cancel an owned job under a row lock; every late writer is fenced by its claim."""

from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.job_error_contract import error_json
from app.core.job_errors import JobNotCancellableError
from app.services.job_lifecycle import JobState, transition
from app.services.job_status import JobStatus, read_job_status


async def _publication_exists(session: AsyncSession, *, job_id: int, user_id: uuid.UUID) -> bool:
    found = await session.scalar(
        text("SELECT 1 FROM publication_requests WHERE user_id = :u AND request_key = :k"),
        {"u": user_id, "k": f"job:{job_id}"},
    )
    return found is not None


async def cancel_job(session: AsyncSession, *, job_id: int, user_id: uuid.UUID) -> JobStatus | None:
    """Cancel `pending|running` for its owner; idempotent once cancelled.

    A foreign or absent job is `None` (404 at the route). A terminal
    `succeeded|failed|dead` job is refused so a published execution is never
    relabelled. The lock is held until the caller's transaction ends, so the
    cancellation and any in-flight publication or ingest store serialize.
    """
    row = await session.execute(
        text("SELECT state FROM jobs WHERE id = :id AND user_id = :u FOR UPDATE"),
        {"id": job_id, "u": user_id},
    )
    state = row.scalar_one_or_none()
    if state is None:
        return None
    current = JobState(str(state))
    if current is JobState.CANCELLED:
        return await read_job_status(session, job_id=job_id, user_id=user_id)
    if current not in (JobState.PENDING, JobState.RUNNING):
        raise JobNotCancellableError()
    if current is JobState.RUNNING and await _publication_exists(
        session, job_id=job_id, user_id=user_id
    ):
        raise JobNotCancellableError()
    edge = transition(current, JobState.CANCELLED)
    await session.execute(
        text(
            "UPDATE jobs SET state = :state, locked_by = NULL, locked_at = NULL,"
            " error = CAST(:error AS jsonb) WHERE id = :id AND user_id = :u"
        ),
        {
            "state": edge.destination.value,
            "error": error_json("cancelled"),
            "id": job_id,
            "u": user_id,
        },
    )
    return await read_job_status(session, job_id=job_id, user_id=user_id)
