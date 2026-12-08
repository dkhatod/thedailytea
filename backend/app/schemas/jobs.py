"""The composer job's answers: what the scheduler did, as a caller reads it.

They used to live in `schemas/editions.py` beside the edition's shapes, and they are not an
edition: a job has a state and an error, and the two endpoints that print them are the job
routes. Moved when that file reached its recorded budget with one field (`plan_index_rows`).
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class JobFailureReason(BaseModel):
    """Why a job failed, in the shape every reason takes: `{kind, code, params}`.

    `error` on the status is the code a caller can branch on (`curated_failed`,
    `edition_page_limit`). This is the record behind it: the stage a curated paper failed
    at and a short code for the error, never a sentence (AGENTS.md, structured reasons).
    """

    kind: str
    code: str
    params: dict[str, object] = Field(default_factory=dict)


class JobStatusResponse(BaseModel):
    status: str
    error: str | None = None
    #: Present when the failed job recorded a structured reason (`app.services.job_failures`).
    reason: JobFailureReason | None = None


class FailedPaperJobResponse(BaseModel):
    id: int
    profile_id: UUID
    status: str
    error: str | None
    updated_at: datetime


class FailedPaperJobsResponse(BaseModel):
    items: list[FailedPaperJobResponse]
