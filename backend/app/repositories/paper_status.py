"""User-scoped reads behind a paper's status (TASK-U0004).

Read-only. Every statement filters by `user_id`. The caller has already
resolved the paper through `ProfileRepository.get`, so another user's paper is
`NotFoundError` before these run.

Scheduled compose jobs are found by their dedupe key,
`compose:{user}:{paper}:{slot}` (`app.services.jobs.dedupe_key`); the
`manual` slot is the reader's own
"Generate my paper" and is not a scheduled edition.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import text

from app.core.job_keys import dedupe_key
from app.core.paper_status import ComposeJob, LatestEdition
from app.repositories.base import BaseRepository


class PaperStatusRepository(BaseRepository):
    async def latest_due_compose_job(
        self, profile_id: uuid.UUID, *, now: datetime
    ) -> ComposeJob | None:
        """The newest scheduled compose job for the paper that is due by `now`."""
        row = await self._session.execute(
            text(
                "SELECT id, state, error->>'code' AS error_code, run_at FROM jobs"
                " WHERE user_id = :u AND kind = 'compose'"
                " AND dedupe_key LIKE :prefix AND dedupe_key <> :manual"
                " AND run_at <= :now"
                " ORDER BY run_at DESC, id DESC LIMIT 1"
            ),
            {
                "u": self.user_id,
                "prefix": f"compose:{self.user_id}:{profile_id}:%",
                "manual": dedupe_key("compose", self.user_id, profile_id, "manual"),
                "now": now,
            },
        )
        record = row.mappings().first()
        if record is None:
            return None
        return ComposeJob(
            id=int(record["id"]),
            state=str(record["state"]),
            error_code=record["error_code"],
            run_at=record["run_at"],
        )

    async def latest_edition(self, profile_id: uuid.UUID) -> LatestEdition | None:
        row = await self._session.execute(
            text(
                "SELECT number, composed_at, trigger FROM editions"
                " WHERE paper_id = :p AND user_id = :u"
                " ORDER BY composed_at DESC, id DESC LIMIT 1"
            ),
            {"p": profile_id, "u": self.user_id},
        )
        record = row.mappings().first()
        if record is None:
            return None
        return LatestEdition(
            number=int(record["number"]),
            composed_at=record["composed_at"],
            trigger=str(record["trigger"]),
        )
