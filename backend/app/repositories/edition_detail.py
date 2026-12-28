"""Compact database reads for one edition's detail response."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncSession

_EDITION_SELECT = (
    "SELECT e.id, e.paper_id, e.number, e.local_date, e.composed_at,"
    " 'ready' AS status, e.style_snapshot AS frozen_layout,"
    " e.source_snapshot AS frozen_sources,"
    " e.cut_window_count, e.cut_seen_count, e.page_count,"
    " NULL::jsonb AS geometry, NULL::jsonb AS type_spec,"
    " e.composition_version AS composer_version, e.notes,"
    " COALESCE((SELECT c.generation FROM read_clearings c"
    "   WHERE c.user_id = :u AND c.scope_key = 'paper:' || e.paper_id::text), 0)"
    "   AS paper_generation,"
    " idx.rows AS plan_index_rows"
)
_EDITION_FROM = (
    " FROM editions e"
    " LEFT JOIN LATERAL ("
    "   SELECT page->'index'->>'rows' AS rows"
    "   FROM jsonb_array_elements(CASE"
    "     WHEN jsonb_typeof(e.composition_plan->'pages') = 'array'"
    "     THEN e.composition_plan->'pages' ELSE '[]'::jsonb END)"
    "     WITH ORDINALITY AS p(page, ord)"
    "   WHERE jsonb_typeof(page->'index'->'rows') = 'number'"
    "     AND page->'index'->>'rows' ~ '^-?[0-9]+$'"
    "   ORDER BY ord LIMIT 1"
    " ) idx ON true"
    " WHERE e.id = :id AND e.user_id = :u"
)
_EDITION = text(_EDITION_SELECT + _EDITION_FROM)
_EDITION_OPEN = text(
    _EDITION_SELECT
    + ", e.renderer_version, e.plan_schema_version, e.artifact_manifest"
    + _EDITION_FROM
)

_ITEMS = text(
    "SELECT ei.rundown_group AS section_key, ei.position, ei.reasons, v.title, v.url,"
    " v.payload->>'open_at' AS open_at, v.type, v.published_at, v.item_id,"
    " ei.item_version_id, i.source_id AS item_source_id"
    " FROM edition_items ei"
    " JOIN item_versions v ON v.id = ei.item_version_id AND v.user_id = :u"
    " JOIN items i ON i.id = v.item_id AND i.user_id = :u"
    " WHERE ei.edition_id = :id AND ei.user_id = :u"
    " ORDER BY ei.rundown_group, ei.position"
)

_PICTURES = text(
    "WITH docs(plan) AS ("
    " SELECT e.composition_plan FROM editions e"
    " WHERE e.id = :id AND e.user_id = :u"
    "   AND e.composition_plan IS NOT NULL"
    " UNION ALL"
    " SELECT p.page_plan FROM edition_page_plans p"
    " JOIN editions e ON e.id = p.edition_id AND e.user_id = p.user_id"
    " WHERE p.edition_id = :id AND p.user_id = :u"
    ")"
    " SELECT pic->>'url' AS url,"
    "   (pic->'missing' = 'true'::jsonb) AS missing,"
    "   pic->>'unmeasured_reason' AS unmeasured_reason"
    " FROM docs, LATERAL jsonb_path_query(docs.plan,"
    "   'strict $.**.picture ? (@.url.type() == \"string\")') AS pic"
    " UNION ALL"
    " SELECT node->>'src', false, NULL"
    " FROM docs, LATERAL jsonb_path_query(docs.plan,"
    '   \'strict $.** ? (@."type" == "picture" && @.src.type() == "string")\') AS node'
)


class EditionDetailReadRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _read_edition(
        self, query: Any, *, user_id: uuid.UUID, edition_id: uuid.UUID
    ) -> dict[str, Any] | None:
        result = await self._session.execute(query, {"id": edition_id, "u": user_id})
        row = result.mappings().first()
        if row is None:
            return None
        record: dict[str, Any] = {str(key): value for key, value in row.items()}
        rows = record.get("plan_index_rows")
        if isinstance(rows, str):
            record["plan_index_rows"] = int(rows)
        return record

    async def read_edition(
        self, *, user_id: uuid.UUID, edition_id: uuid.UUID, version: str | None = None
    ) -> dict[str, Any] | None:
        return await self._read_edition(_EDITION, user_id=user_id, edition_id=edition_id)

    async def read_openable_edition(
        self, *, user_id: uuid.UUID, edition_id: uuid.UUID
    ) -> dict[str, Any] | None:
        return await self._read_edition(_EDITION_OPEN, user_id=user_id, edition_id=edition_id)

    async def read_items(self, *, user_id: uuid.UUID, edition_id: uuid.UUID) -> list[RowMapping]:
        result = await self._session.execute(_ITEMS, {"id": edition_id, "u": user_id})
        return list(result.mappings())

    async def read_printed_pictures(
        self, *, user_id: uuid.UUID, edition_id: uuid.UUID, version: str | None = None
    ) -> list[dict[str, Any]]:
        result = await self._session.execute(_PICTURES, {"id": edition_id, "u": user_id})
        return [
            {
                "url": row["url"],
                "missing": row["missing"],
                "unmeasured_reason": row["unmeasured_reason"],
            }
            for row in result.mappings()
        ]
