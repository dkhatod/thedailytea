"""What a failed job records and what a reader may see of it.

`jobs.error` is a typed JSON object (`Job.error {code,category,retryable,reason?}`),
never a sentence: a reader of a failed job learns what class of failure it was.
The typed contract lives in `app.core.job_error_contract`; this module is the
service that turns an exception into it and reads a user's recent failed jobs.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from collections.abc import Mapping
from typing import TypedDict

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import JobError
from app.core.job_error_contract import error_json as error_json
from app.core.job_error_contract import error_payload as error_payload
from app.core.job_error_contract import job_error, normalize_job_error
from app.services.job_lifecycle import JobState

COMPOSE_FAILED = "compose_failed"

# why: reader sees only allowlisted failure codes · docs/job-failure-observability-design.md
_READER_ERRORS = frozenset(
    {"compose_failed", "bad_payload", "stale_running", "edition_page_limit", "curated-failed"}
)


class FailedPaperJob(TypedDict):
    id: int
    profile_id: uuid.UUID
    status: str
    error: JobError | None
    updated_at: datetime


def failure_error(error: Exception) -> JobError:
    """The typed `Job.error` for a raised failure; never exception prose."""
    code = getattr(error, "code", None)
    reason = getattr(error, "reason", None)
    return job_error(
        code if isinstance(code, str) and code else COMPOSE_FAILED, reason=reason
    )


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
            " j.error AS error, j.updated_at"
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
    items: list[FailedPaperJob] = []
    for row in rows.mappings():
        raw = row["error"]
        raw_code = raw.get("code") if isinstance(raw, Mapping) else raw
        error = normalize_job_error(raw) if raw_code in _READER_ERRORS else None
        items.append(
            FailedPaperJob(
                id=row["id"],
                profile_id=row["profile_id"],
                status=row["status"],
                error=error,
                updated_at=row["updated_at"],
            )
        )
    return items
