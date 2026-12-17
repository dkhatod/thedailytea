"""Per-source next-attempt times: the persisted half of a fetch deferral.

`source_state.next_fetch_at` already exists (migration 0001) with a due index but no
reader until now. A deferral writes it; a run that finishes clears or replaces it from
what the source still owes (a queued story's earliest next check, or none).
"""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import text

from app.repositories.base import BaseRepository, rowcount
from app.repositories.errors import NotFoundError


class SourceDeferRepository(BaseRepository):
    async def set_next_fetch_at(self, source_id: uuid.UUID, when: dt.datetime | None) -> None:
        """Set (or clear, with `None`) this source's next-attempt time, scoped by owner."""
        result = await self._session.execute(
            text(
                "INSERT INTO source_state (source_id, next_fetch_at)"
                " SELECT s.id, :when FROM sources s"
                " WHERE s.id = :id AND s.user_id = :user_id"
                " ON CONFLICT (source_id) DO UPDATE SET next_fetch_at = EXCLUDED.next_fetch_at"
            ),
            {"id": source_id, "user_id": self.user_id, "when": when},
        )
        if rowcount(result) == 0:
            raise NotFoundError("source")

    async def next_fetch_at_map(self) -> dict[uuid.UUID, dt.datetime]:
        """This owner's sources that carry a next-attempt time, by source id."""
        rows = await self._session.execute(
            text(
                "SELECT s.id, st.next_fetch_at FROM sources s"
                " JOIN source_state st ON st.source_id = s.id"
                " WHERE s.user_id = :user_id AND st.next_fetch_at IS NOT NULL"
            ),
            {"user_id": self.user_id},
        )
        return {row[0]: row[1] for row in rows.all()}
