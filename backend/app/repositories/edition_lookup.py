"""The edition-opening lookup: match, neighbours and sidebar in one scoped statement."""

from __future__ import annotations

import uuid

from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncSession

_OPENING_SQL = text(
    """
    WITH match AS MATERIALIZED (
        SELECT e.id, e.number FROM editions e
          JOIN papers p ON p.id = e.paper_id AND p.user_id = e.user_id
         WHERE e.paper_id = :p AND e.user_id = :u AND e.number = :n
    ), lower AS (
        SELECT o.id FROM match m JOIN LATERAL (
            SELECT o.id FROM editions o
             WHERE o.paper_id = :p AND o.user_id = :u AND o.number < m.number
             ORDER BY o.number DESC LIMIT 1
        ) o ON true
    ), higher AS (
        SELECT o.id FROM match m JOIN LATERAL (
            SELECT o.id FROM editions o
             WHERE o.paper_id = :p AND o.user_id = :u AND o.number > m.number
             ORDER BY o.number ASC LIMIT 1
        ) o ON true
    ), recent AS (
        SELECT e.id FROM match m JOIN LATERAL (
            SELECT e.id FROM editions e
             WHERE e.paper_id = :p AND e.user_id = :u
             ORDER BY e.composed_at DESC, e.id DESC LIMIT :l
        ) e ON true
    ), roles AS (
        SELECT id, true AS is_match, false AS is_previous,
               false AS is_next, false AS is_recent FROM match
        UNION ALL SELECT id, false, true, false, false FROM lower
        UNION ALL SELECT id, false, false, true, false FROM higher
        UNION ALL SELECT id, false, false, false, true FROM recent
    ), selected AS (
        SELECT id, bool_or(is_match) AS is_match, bool_or(is_previous) AS is_previous,
               bool_or(is_next) AS is_next, bool_or(is_recent) AS is_recent
          FROM roles GROUP BY id
    )
    SELECT e.id, e.number, e.local_date, e.composed_at, 'ready' AS status,
           e.cut_window_count, e.cut_seen_count,
           COALESCE(ic.item_count, 0) AS item_count,
           COALESCE(cc.cut_count, 0) AS cut_count,
           s.is_match, s.is_previous, s.is_next, s.is_recent
      FROM selected s JOIN LATERAL (
          SELECT e.id, e.number, e.local_date, e.composed_at, e.cut_window_count,
                 e.cut_seen_count
            FROM editions e WHERE e.id = s.id AND e.user_id = :u LIMIT 1
      ) e ON true
      LEFT JOIN (
          SELECT ei.edition_id AS id, count(DISTINCT ei.item_version_id) AS item_count
            FROM edition_items ei
           WHERE ei.user_id = :u
             AND ei.edition_id = ANY(ARRAY(SELECT id FROM selected))
           GROUP BY ei.edition_id
      ) ic ON ic.id = e.id
      LEFT JOIN (
          SELECT c.edition_id AS id, count(*) AS cut_count
            FROM edition_cuts c
           WHERE c.user_id = :u
             AND c.edition_id = ANY(ARRAY(SELECT id FROM selected))
           GROUP BY c.edition_id
      ) cc ON cc.id = e.id
     ORDER BY s.is_recent DESC, e.composed_at DESC, e.id DESC
    """
)


class EditionLookupRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def opening(
        self, *, profile_id: uuid.UUID, user_id: uuid.UUID, number: int, recent_limit: int
    ) -> list[RowMapping]:
        rows = await self._session.execute(
            _OPENING_SQL, {"p": profile_id, "u": user_id, "n": number, "l": recent_limit}
        )
        return list(rows.mappings())
