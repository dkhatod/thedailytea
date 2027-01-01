"""One ingest attempt: the run row it opens, and the fence that says it still owns the job.

The attempt's own record, apart from the store it writes into
(`app.repositories.pool`): `source_runs` carries the attempt's status, timings,
counts and error, and `jobs` is the queue row it must still own for the writes
that follow to count. Neither touches `items` or `item_versions`.

Nothing here commits: the caller owns the transaction. Every statement is scoped
by `user_id`.
"""

from __future__ import annotations

import datetime as dt
import json
import uuid
from typing import Any

from sqlalchemy import text

from app.repositories.base import BaseRepository


class IngestAttemptRepository(BaseRepository):
    async def start_run(
        self,
        source_id: uuid.UUID,
        *,
        started_at: dt.datetime,
        fetch_policy: str = "stealth",
        policy_reason: dict[str, Any] | None = None,
    ) -> int:
        row = await self._session.execute(
            text(
                "INSERT INTO source_runs (source_id, user_id, started_at, status,"
                " fetch_policy, policy_reason)"
                " VALUES (:source_id, :user_id, :started_at, 'running', :fetch_policy,"
                " CAST(:policy_reason AS jsonb)) RETURNING id"
            ),
            {
                "source_id": source_id,
                "user_id": self.user_id,
                "started_at": started_at,
                "fetch_policy": fetch_policy,
                "policy_reason": json.dumps(policy_reason) if policy_reason is not None else None,
            },
        )
        return row.scalar_one()

    async def finish_run(
        self,
        run_id: int,
        *,
        status: str,
        finished_at: dt.datetime,
        duration_ms: int,
        items_seen: int = 0,
        items_new: int = 0,
        items_invalid: int = 0,
        error_code: str | None = None,
        error_detail: str | None = None,
    ) -> None:
        await self._session.execute(
            text(
                "UPDATE source_runs SET status = :status, finished_at = :finished_at,"
                " duration_ms = :duration_ms, items_seen = :seen, items_new = :new,"
                " items_invalid = :invalid, error_code = :error_code,"
                " error_detail = :error_detail"
                " WHERE id = :id AND user_id = :user_id"
            ),
            {
                "id": run_id,
                "user_id": self.user_id,
                "status": status,
                "finished_at": finished_at,
                "duration_ms": duration_ms,
                "seen": items_seen,
                "new": items_new,
                "invalid": items_invalid,
                "error_code": error_code,
                "error_detail": error_detail,
            },
        )

    async def attempt_is_current(self, fence: tuple[int, str, int]) -> bool:
        """Whether this job attempt still owns its job (slice B stale fence).

        A reaped-and-reclaimed attempt (another worker, or a newer attempt
        number) must store nothing: its fetch is a delayed duplicate of an
        observation the current attempt may already have written.
        """
        job_id, worker, attempt = fence
        found = await self._session.scalar(
            text(
                "SELECT 1 FROM jobs WHERE id = :id AND user_id = :user_id"
                " AND state = 'running' AND locked_by = :worker AND attempts = :attempt FOR UPDATE"
            ),
            {"id": job_id, "user_id": self.user_id, "worker": worker, "attempt": attempt},
        )
        return found is not None
