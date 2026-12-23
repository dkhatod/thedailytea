"""Read an owned job's state and typed error, and check paper ownership."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import JobError
from app.core.job_error_contract import normalize_job_error
from app.repositories.ingest_attempts import IngestAttemptRepository


@dataclass(frozen=True)
class JobStatus:
    state: str
    error: JobError | None


async def read_job_status(
    session: AsyncSession, *, job_id: int, user_id: uuid.UUID
) -> JobStatus | None:
    """This user's job state and typed error, or `None` for a foreign/absent job."""
    row = await session.execute(
        text("SELECT state, error FROM jobs WHERE id = :id AND user_id = :u"),
        {"id": job_id, "u": user_id},
    )
    record = row.mappings().first()
    if record is None:
        return None
    return JobStatus(state=str(record["state"]), error=normalize_job_error(record["error"]))


async def commit_if_claim_current(
    session: AsyncSession, fence: tuple[int, str, int], user_id: uuid.UUID
) -> bool:
    """Commit the edition only while this claim owns the job row (serialized with cancel)."""
    if not await IngestAttemptRepository(session, user_id=user_id).attempt_is_current(fence):
        await session.rollback()
        return False
    await session.commit()
    return True


async def owns_paper(session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID) -> bool:
    found = await session.scalar(
        text("SELECT 1 FROM papers WHERE id = :p AND user_id = :u"),
        {"p": profile_id, "u": user_id},
    )
    return found is not None
