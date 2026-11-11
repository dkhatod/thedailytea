"""The composer job's answers: what the scheduler did, as a caller reads it.

They used to live in `schemas/editions.py` beside the edition's shapes, and they are not an
edition: a job has a state and an error, and the two endpoints that print them are the job
routes. Moved when that file reached its recorded budget with one field (`plan_index_rows`).
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class JobStatusResponse(BaseModel):
    status: str
    error: str | None = None


class FailedPaperJobResponse(BaseModel):
    id: int
    profile_id: UUID
    status: str
    error: str | None
    updated_at: datetime


class FailedPaperJobsResponse(BaseModel):
    items: list[FailedPaperJobResponse]
