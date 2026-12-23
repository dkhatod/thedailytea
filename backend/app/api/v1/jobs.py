"""Job routes: owned status with typed error, recent failures, and cancellation."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.core.auth import service as auth_service
from app.core.errors import AppError
from app.schemas.jobs import (
    FailedPaperJobResponse,
    FailedPaperJobsResponse,
    JobErrorResponse,
    JobStatusResponse,
)
from app.services import job_cancel
from app.services.job_failures import recent_failed_paper_jobs
from app.services.job_status import JobStatus, owns_paper, read_job_status

jobs_router = APIRouter(
    tags=["jobs"], dependencies=[Depends(require_same_origin)]
)


class NotFoundError(AppError):
    code = "not_found"
    http_status = 404

    def __init__(self, resource: str = "resource") -> None:
        super().__init__(f"{resource} not found")
        self.resource = resource


def _status_response(job: JobStatus) -> JobStatusResponse:
    error = JobErrorResponse.model_validate(job.error) if job.error is not None else None
    return JobStatusResponse(status=job.state, error=error)


@jobs_router.get("/jobs/failures")
async def list_failed_paper_jobs(
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
    limit: int = Query(default=20, ge=1, le=100),
    profile_id: uuid.UUID | None = None,
    unresolved: bool = False,
    error_code: Literal["edition_page_limit"] | None = None,
) -> FailedPaperJobsResponse:
    if profile_id is not None and not await owns_paper(
        session, user_id=user.id, profile_id=profile_id
    ):
        raise NotFoundError("profile")
    jobs = await recent_failed_paper_jobs(
        session,
        user_id=user.id,
        limit=limit,
        profile_id=profile_id,
        unresolved=unresolved,
        error_code=error_code,
    )
    return FailedPaperJobsResponse(items=[FailedPaperJobResponse(**job) for job in jobs])


@jobs_router.get("/jobs/{job_id}")
async def get_job(
    job_id: int,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> JobStatusResponse:
    job = await read_job_status(session, job_id=job_id, user_id=user.id)
    if job is None:
        raise NotFoundError("job")
    return _status_response(job)


@jobs_router.post("/jobs/{job_id}/cancel")
async def cancel_job(
    job_id: int,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> JobStatusResponse:
    job = await job_cancel.cancel_job(session, job_id=job_id, user_id=user.id)
    if job is None:
        raise NotFoundError("job")
    await session.commit()
    return _status_response(job)
