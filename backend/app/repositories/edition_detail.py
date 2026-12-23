"""Compact database reads for one edition's detail response."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage_codec import unpack_json
from app.repositories.item_payload import open_at, payload_object

_EDITION = text(
    "SELECT e.id, e.paper_id AS profile_id, e.number, e.local_date, e.composed_at,"
    " 'ready' AS status, e.style_snapshot AS frozen_layout,"
    " e.source_snapshot AS frozen_sources,"
    " e.cut_window_count, e.cut_seen_count, e.page_count,"
    " NULL::jsonb AS geometry, NULL::jsonb AS type_spec,"
    " e.composition_version AS composer_version, e.notes,"
    " COALESCE((SELECT c.generation FROM read_clearings c"
    "   WHERE c.user_id = :u AND c.scope_key = 'user'), 0) AS read_generation,"
    " COALESCE((SELECT c.generation FROM read_clearings c"
    "   WHERE c.user_id = :u AND c.scope_key = 'paper:' || e.paper_id::text), 0)"
    "   AS paper_generation,"
    " idx.rows AS plan_index_rows"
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

_ITEMS = text(
    "SELECT ei.rundown_group AS section_key, ei.position, ei.reasons, v.title, v.url,"
    " v.payload, v.payload_brotli, v.type, v.published_at, v.item_id, ei.item_version_id"
    " FROM edition_items ei"
    " JOIN item_versions v ON v.id = ei.item_version_id AND v.user_id = :u"
    " WHERE ei.edition_id = :id AND ei.user_id = :u"
    " ORDER BY ei.rundown_group, ei.position"
)

_PLAN_DOCS = text(
    "SELECT 0 AS kind, e.composition_plan AS composer, NULL::bytea AS packed"
    " FROM editions e WHERE e.id = :id AND e.user_id = :u"
    " UNION ALL"
    " SELECT 1, NULL::jsonb, p.page_plan FROM edition_page_plans p"
    " JOIN editions e ON e.id = p.edition_id AND e.user_id = p.user_id"
    " WHERE p.edition_id = :id AND p.user_id = :u"
)


def _pictures_in(node: object, found: list[dict[str, Any]]) -> None:
    if isinstance(node, Mapping):
        picture = node.get("picture")
        if isinstance(picture, Mapping) and isinstance(picture.get("url"), str):
            reason = picture.get("unmeasured_reason")
            found.append(
                {
                    "url": picture["url"],
                    "missing": picture.get("missing") is True,
                    "unmeasured_reason": reason if isinstance(reason, str) else None,
                }
            )
        if node.get("type") == "picture" and isinstance(node.get("src"), str):
            found.append({"url": node["src"], "missing": False, "unmeasured_reason": None})
        for value in node.values():
            _pictures_in(value, found)
    elif isinstance(node, list):
        for value in node:
            _pictures_in(value, found)


class EditionDetailReadRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def read_edition(
        self, *, user_id: uuid.UUID, edition_id: uuid.UUID, version: str | None = None
    ) -> dict[str, Any] | None:
        result = await self._session.execute(_EDITION, {"id": edition_id, "u": user_id})
        row = result.mappings().first()
        if row is None:
            return None
        record: dict[str, Any] = {str(key): value for key, value in row.items()}
        rows = record.get("plan_index_rows")
        if isinstance(rows, str):
            record["plan_index_rows"] = int(rows)
        return record

    async def read_items(
        self, *, user_id: uuid.UUID, edition_id: uuid.UUID
    ) -> list[dict[str, Any]]:
        result = await self._session.execute(_ITEMS, {"id": edition_id, "u": user_id})
        rows: list[dict[str, Any]] = []
        for mapping in result.mappings():
            row: dict[str, Any] = dict(mapping)
            payload = payload_object(row.pop("payload"), row.pop("payload_brotli"))
            row["open_at"] = open_at(payload)
            rows.append(row)
        return rows

    async def read_printed_pictures(
        self, *, user_id: uuid.UUID, edition_id: uuid.UUID, version: str | None = None
    ) -> list[dict[str, Any]]:
        result = await self._session.execute(_PLAN_DOCS, {"id": edition_id, "u": user_id})
        found: list[dict[str, Any]] = []
        for kind, composer, packed in result.all():
            plan = unpack_json(bytes(packed)) if kind == 1 else composer
            if isinstance(plan, Mapping):
                _pictures_in(plan, found)
        return found
