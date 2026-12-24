from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.errors import RateLimitedError
from app.core.job_errors import QueueSaturatedError


@dataclass(frozen=True)
class AdmissionPolicy:
    max_pending_jobs: int = 200
    max_pending_per_user: int = 20
    retry_after_s: int = 5

    def __post_init__(self) -> None:
        if self.max_pending_jobs < 1 or self.max_pending_per_user < 1:
            raise ValueError("admission limits must be positive")
        if self.retry_after_s < 1:
            raise ValueError("retry_after_s must be positive")


DEFAULT_ADMISSION_POLICY = AdmissionPolicy()


async def admit_job(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    policy: AdmissionPolicy | None = None,
) -> None:
    active = policy if policy is not None else DEFAULT_ADMISSION_POLICY
    row = await session.execute(
        text(
            "SELECT"
            " (SELECT count(*) FROM jobs WHERE state = 'pending') AS total,"
            " (SELECT count(*) FROM jobs WHERE user_id = :u AND state = 'pending') AS mine"
        ),
        {"u": user_id},
    )
    total, mine = row.one()
    if int(total) >= active.max_pending_jobs:
        raise QueueSaturatedError(retry_after=active.retry_after_s)
    if int(mine) >= active.max_pending_per_user:
        raise RateLimitedError("too many pending jobs", retry_after=active.retry_after_s)
