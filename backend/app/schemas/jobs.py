"""The composer job's answers: what the scheduler did, as a caller reads it."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, SerializerFunctionWrapHandler, model_serializer


class JobFailureReason(BaseModel):
    """Why a job failed, in the shape every reason takes: `{kind, code, params}`."""

    kind: str
    code: str
    params: dict[str, object] = Field(default_factory=dict)


class JobErrorResponse(BaseModel):
    """The typed `Job.error`: code, kernel category, retryable flag and optional reason."""

    code: str
    category: str
    retryable: bool
    reason: JobFailureReason | None = None

    @model_serializer(mode="wrap")
    def _omit_absent_reason(self, handler: SerializerFunctionWrapHandler):
        data = handler(self)
        if data.get("reason") is None:
            data.pop("reason", None)
        return data


class JobStatusResponse(BaseModel):
    status: str
    error: JobErrorResponse | None = None


class FailedPaperJobResponse(BaseModel):
    id: int
    profile_id: UUID
    status: str
    error: JobErrorResponse | None
    updated_at: datetime


class FailedPaperJobsResponse(BaseModel):
    items: list[FailedPaperJobResponse]
