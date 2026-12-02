"""Ownership-scoped, bounded archive reads."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select, text

from app.repositories.base import BaseRepository

# Search only edition placements and their immutable item versions. strpos treats
# percent, underscore, and backslash as ordinary characters rather than LIKE syntax.
_FILTER = """
 e.user_id = :u
 AND (CAST(:start AS timestamptz) IS NULL OR e.composed_at >= :start)
 AND (CAST(:end AS timestamptz) IS NULL OR e.composed_at < :end)
 AND (CAST(:paper AS uuid) IS NULL OR e.profile_id = :paper)
 AND (CAST(:q AS text) IS NULL OR EXISTS (
   SELECT 1 FROM edition_items ei
   JOIN item_versions v ON v.id = ei.item_version_id AND v.user_id = :u
   WHERE ei.edition_id = e.id AND ei.user_id = :u AND (
     strpos(lower(COALESCE(ei.display->'brief'->>'headline', v.title, '')), lower(:q)) > 0
     OR EXISTS (
       SELECT 1 FROM jsonb_array_elements(CASE WHEN jsonb_typeof(ei.reasons) = 'array'
         THEN ei.reasons ELSE '[]'::jsonb END) r
       WHERE r->>'code' = 'matched_feed' AND
         strpos(lower(COALESCE(e.frozen_sources->(r->'params'->>'alias')->>'name',
                                r->'params'->>'alias', '')), lower(:q)) > 0
     )
   )
 ))
"""


class ArchiveRepository(BaseRepository):
    async def papers(self) -> list[Any]:
        rows = await self.session.execute(
            text("SELECT id, name FROM profiles WHERE user_id = :u ORDER BY created_at, id"),
            {"u": self.user_id},
        )
        return list(rows.mappings())

    async def months(self) -> list[Any]:
        rows = await self.session.execute(
            text(
                "SELECT to_char(composed_at AT TIME ZONE 'UTC', 'YYYY-MM') AS month,"
                " count(*) AS count"
                " FROM editions WHERE user_id = :u GROUP BY 1 ORDER BY 1 DESC"
            ),
            {"u": self.user_id},
        )
        return list(rows.mappings())

    async def page(
        self,
        *,
        start: datetime | None,
        end: datetime | None,
        paper: uuid.UUID | None,
        q: str | None,
        cursor: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> tuple[int, list[Any], list[Any]]:
        params = {"u": self.user_id, "start": start, "end": end, "paper": paper, "q": q}
        total = await self.session.scalar(
            select(text("count(*)")).select_from(text("editions e")).where(text(_FILTER)), params
        )
        page_params = {
            **params,
            "cursor_time": cursor[0] if cursor else None,
            "cursor_id": cursor[1] if cursor else None,
            "limit": limit + 1,
        }
        rows = await self.session.execute(
            select(text("e.id, e.profile_id, e.number, e.composed_at, e.frozen_sources"))
            .select_from(text("editions e"))
            .where(text(_FILTER))
            .where(text(
                "(CAST(:cursor_time AS timestamptz) IS NULL OR"
                " (e.composed_at, e.id) < (:cursor_time, CAST(:cursor_id AS uuid)))"
            ))
            .order_by(text("e.composed_at DESC, e.id DESC"))
            .limit(limit + 1),
            page_params,
        )
        editions = list(rows.mappings())
        ids = [row["id"] for row in editions[:limit]]
        if not ids:
            return int(total or 0), editions, []
        placements = await self.session.execute(
            text(
                "SELECT ei.edition_id, ei.section_key, ei.position, ei.page, ei.row, ei.col,"
                " ei.part, ei.role, ei.block_start, ei.block_end, ei.display, ei.reasons,"
                " v.item_id, v.title, v.payload"
                " FROM edition_items ei JOIN item_versions v"
                " ON v.id = ei.item_version_id AND v.user_id = :u"
                " JOIN editions e ON e.id = ei.edition_id AND e.user_id = :u"
                " WHERE ei.user_id = :u AND ei.edition_id = ANY(:ids)"
                " ORDER BY ei.edition_id, ei.page NULLS LAST, ei.row NULLS LAST,"
                " ei.col NULLS LAST, ei.section_key, ei.position, ei.id"
            ),
            {"u": self.user_id, "ids": ids},
        )
        return int(total or 0), editions, list(placements.mappings())
