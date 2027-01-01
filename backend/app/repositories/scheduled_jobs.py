"""Active scheduled jobs touched by a paper schedule timezone change."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text

from app.repositories.base import BaseRepository


@dataclass(frozen=True)
class ActiveJob:
    id: int
    kind: str
    state: str
    dedupe_key: str
    payload: Mapping[str, object]
    run_at: datetime


class ScheduledJobRepo(BaseRepository):
    async def active_for_profile(
        self, profile_id: uuid.UUID, *, ingest_prefix: str, compose_prefix: str
    ) -> list[ActiveJob]:
        """Lock this user's active ingest/compose rows that can belong to the paper."""
        rows = await self._session.execute(
            text(
                "SELECT id, kind, state, dedupe_key, payload, run_at FROM jobs"
                " WHERE user_id = :u AND kind IN ('ingest', 'compose')"
                " AND state IN ('pending', 'running')"
                " AND (payload->>'profile_id' = :p OR dedupe_key LIKE :ip OR dedupe_key LIKE :cp)"
                " ORDER BY id FOR UPDATE"
            ),
            {
                "u": self.user_id,
                "p": str(profile_id),
                "ip": ingest_prefix + "%",
                "cp": compose_prefix + "%",
            },
        )
        return [
            ActiveJob(
                id=int(row["id"]),
                kind=str(row["kind"]),
                state=str(row["state"]),
                dedupe_key=str(row["dedupe_key"]),
                payload=row["payload"] if isinstance(row["payload"], Mapping) else {},
                run_at=row["run_at"],
            )
            for row in rows.mappings()
        ]

    async def has_terminal(self, key: str) -> bool:
        row = await self._session.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM jobs"
                " WHERE user_id = :u AND dedupe_key = :key"
                " AND state NOT IN ('pending', 'running'))"
            ),
            {"u": self.user_id, "key": key},
        )
        return bool(row.scalar_one())

    async def delete_pending(self, ids: list[int]) -> int:
        row = await self._session.execute(
            text("DELETE FROM jobs WHERE user_id = :u AND id = ANY(:ids) AND state = 'pending'"),
            {"u": self.user_id, "ids": ids},
        )
        return int(getattr(row, "rowcount", 0) or 0)
