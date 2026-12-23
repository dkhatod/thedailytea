"""What a failed job records and what a reader may see of it.

`jobs.error` is a typed JSON object (`Job.error {code,category,retryable,reason?}`),
never a sentence (docs/job-failure-observability-design.md): a reader of a failed
job learns what class of failure it was, and a message with content in it would
be a leak waiting for a log line. So a service that knows why it refused states
the code on its error, and `jobs.result` keeps the reason in the shape every reason
takes (`{kind, code, params}`, never prose).

One home for both, because the compose job is no longer the only job whose failures say
what they are: the legacy engine names `edition_page_limit`, and the curated engine names
`curated-failed` with the stage it failed at.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Mapping
from datetime import datetime
from typing import TypedDict

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import JOB_ERROR_CATEGORIES, JobError
from app.services.job_lifecycle import JobState

#: What a job records when its error names nothing more specific.
COMPOSE_FAILED = "compose_failed"

_ERROR_CLASS: dict[str, tuple[str, bool]] = {
    "compose_failed": ("internal", False),
    "edition_page_limit": ("internal", False),
    "curated-failed": ("internal", False),
    "bad_payload": ("validation", False),
    "attempts_exhausted": ("internal", False),
    "stale_running": ("internal", False),
}

# why: reader sees only allowlisted failure codes · docs/job-failure-observability-design.md
_READER_ERRORS = frozenset(
    {"compose_failed", "bad_payload", "stale_running", "edition_page_limit", "curated-failed"}
)


class FailedPaperJob(TypedDict):
    id: int
    profile_id: uuid.UUID
    status: str
    error: str | None
    updated_at: datetime


def failure_code(error: Exception) -> str:
    """The code a failed job records: the error's own, or the compose default."""
    code = getattr(error, "code", None)
    return code if isinstance(code, str) and code else COMPOSE_FAILED


def _failure_reason(error: object) -> dict[str, object] | None:
    reason = getattr(error, "reason", None)
    return dict(reason) if isinstance(reason, Mapping) else None


def failure_result(error: Exception) -> dict[str, object] | None:
    """The structured reason a failed job keeps, or `None` when the error states none."""
    reason = _failure_reason(error)
    return {"reason": reason} if reason is not None else None


def _classification(error: Exception, code: str) -> tuple[str, bool]:
    category, retryable = _ERROR_CLASS.get(code, ("internal", False))
    stated_category = getattr(error, "category", None)
    if isinstance(stated_category, str) and stated_category in JOB_ERROR_CATEGORIES:
        category = stated_category
    stated_retryable = getattr(error, "retryable", None)
    if isinstance(stated_retryable, bool):
        retryable = stated_retryable
    return category, retryable


def failure_error(error: Exception) -> JobError:
    """The typed `Job.error` for a raised failure."""
    code = failure_code(error)
    category, retryable = _classification(error, code)
    payload: JobError = {"code": code, "category": category, "retryable": retryable}
    reason = _failure_reason(error)
    if reason is not None:
        payload["reason"] = reason
    return payload


def error_payload(error: str | Mapping[str, object] | None) -> dict[str, object] | None:
    """Normalize a failure code or typed error into the stored `Job.error` value."""
    if error is None:
        return None
    if isinstance(error, str):
        category, retryable = _ERROR_CLASS.get(error, ("internal", False))
        return {"code": error, "category": category, "retryable": retryable}
    return dict(error)


def error_json(
    error: str | Mapping[str, object] | None,
    *,
    reason: Mapping[str, object] | None = None,
) -> str | None:
    """The JSONB text for `jobs.error`, optionally carrying the structured reason."""
    payload = error_payload(error)
    if payload is not None and reason is not None:
        payload = {**payload, "reason": dict(reason)}
    return json.dumps(payload) if payload is not None else None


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
            " j.error->>'code' AS error, j.updated_at"
            " FROM jobs j JOIN papers p ON p.id::text = j.payload->>'profile_id'"
            " AND p.user_id = :u WHERE j.user_id = :u AND j.kind = 'compose'"
            " AND j.state IN (:failed, :dead)"
            " AND (CAST(:profile_id AS uuid) IS NULL OR p.id = CAST(:profile_id AS uuid))"
            " AND (CAST(:error_code AS text) IS NULL"
            " OR j.error->>'code' = CAST(:error_code AS text))"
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
