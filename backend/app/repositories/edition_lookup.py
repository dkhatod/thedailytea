"""Look up one edition by its paper number, with its neighbours (read-path-1).

The open path used to page the editions list until the number appeared (`findEdition`,
3+ SQL and up to 100 summaries per page). Here the edition is found by `(profile, user,
number)` in one statement; the nearest older/newer rows are read in a second. Every read
is scoped by `user_id`; another reader's paper is simply not found (404, never 403).
"""

from __future__ import annotations

import uuid

from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncSession

_MATCH_SQL = text(
    """
    SELECT e.id, e.number, e.composed_at, 'ready' AS status,
           e.cut_window_count, e.cut_seen_count,
           (SELECT count(DISTINCT ei.item_version_id) FROM edition_items ei
             WHERE ei.edition_id = e.id AND ei.user_id = :u) AS item_count,
           (SELECT count(*) FROM edition_cuts c
             WHERE c.edition_id = e.id AND c.user_id = :u) AS cut_count,
           (SELECT max(o.number) FROM editions o
             WHERE o.paper_id = e.paper_id AND o.user_id = :u
               AND o.number < e.number) AS previous_number,
           (SELECT min(o.number) FROM editions o
             WHERE o.paper_id = e.paper_id AND o.user_id = :u
               AND o.number > e.number) AS next_number
      FROM editions e
      JOIN papers p ON p.id = e.paper_id AND p.user_id = e.user_id
     WHERE e.paper_id = :p AND e.user_id = :u AND e.number = :n
    """
)
_NEIGHBOURS_SQL = text(
    """
    SELECT e.id, e.number, e.composed_at, 'ready' AS status,
           e.cut_window_count, e.cut_seen_count,
           (SELECT count(DISTINCT ei.item_version_id) FROM edition_items ei
             WHERE ei.edition_id = e.id AND ei.user_id = :u) AS item_count,
           (SELECT count(*) FROM edition_cuts c
             WHERE c.edition_id = e.id AND c.user_id = :u) AS cut_count
      FROM editions e
     WHERE e.paper_id = :p AND e.user_id = :u AND e.number IN (:prev, :next)
    """
)


class EditionLookupRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def by_number(
        self, *, profile_id: uuid.UUID, user_id: uuid.UUID, number: int
    ) -> RowMapping | None:
        """The edition summary plus the numbers of its nearest older/newer neighbours."""
        rows = await self._session.execute(_MATCH_SQL, {"p": profile_id, "u": user_id, "n": number})
        return rows.mappings().first()

    async def neighbours(
        self,
        *,
        profile_id: uuid.UUID,
        user_id: uuid.UUID,
        previous: int | None,
        next: int | None,
    ) -> dict[int, RowMapping]:
        """The neighbour summaries keyed by edition number (neither -> no read)."""
        if previous is None and next is None:
            return {}
        rows = await self._session.execute(
            _NEIGHBOURS_SQL,
            {"p": profile_id, "u": user_id, "prev": previous, "next": next},
        )
        return {int(row["number"]): row for row in rows.mappings()}
