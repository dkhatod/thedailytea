"""Bounded Home counts: stored local_date membership in one aggregate read."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import text

from app.repositories.base import BaseRepository


class HomeReadRepo(BaseRepository):
    async def today_counts(self, profile_id: uuid.UUID, *, day: date) -> tuple[int, int]:
        """(fresh, quiet) editions stored on the paper-local day."""
        row = await self._session.execute(
            text(
                "SELECT"
                " COALESCE(SUM(CASE WHEN c.item_count > 0 THEN 1 ELSE 0 END), 0) AS fresh,"
                " COALESCE(SUM(CASE WHEN c.item_count = 0 THEN 1 ELSE 0 END), 0) AS quiet"
                " FROM ("
                "  SELECT e.id, count(DISTINCT ei.item_version_id) AS item_count"
                "  FROM editions e LEFT JOIN edition_items ei"
                "   ON ei.edition_id = e.id AND ei.user_id = e.user_id"
                "  WHERE e.profile_id = :p AND e.user_id = :u AND e.local_date = :d"
                "  GROUP BY e.id"
                " ) c"
            ),
            {"p": profile_id, "u": self.user_id, "d": day},
        )
        record = row.mappings().one()
        return int(record["fresh"]), int(record["quiet"])
