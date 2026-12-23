"""Owned latest-version search: metadata in SQL, prose terms against decoded payloads."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import text

from app.repositories.base import BaseRepository
from app.repositories.item_payload import payload_object

_META = text("""
SELECT i.id AS item_id, v.id AS item_version_id, s.id AS source_id,
       s.name AS source_name, v.type, v.title, v.url, v.published_at,
       v.fetched_at, i.created_at
FROM items i
JOIN sources s ON s.id = i.source_id AND s.user_id = i.user_id AND s.user_id = :user_id
JOIN LATERAL (
    SELECT id, type, title, url, published_at, fetched_at
    FROM item_versions
    WHERE item_id = i.id AND user_id = i.user_id AND user_id = :user_id
    ORDER BY revision DESC LIMIT 1
) v ON true
WHERE i.user_id = :user_id
  AND (NOT CAST(:seen_only AS boolean) OR EXISTS (
    SELECT 1 FROM edition_items seen
    JOIN item_versions printed ON printed.id = seen.item_version_id
      AND printed.user_id = seen.user_id
    WHERE seen.user_id = :user_id AND printed.item_id = i.id
  ))
  AND (CAST(:created_at AS timestamptz) IS NULL OR
       (i.created_at, i.id) < (CAST(:created_at AS timestamptz), CAST(:item_id AS uuid)))
ORDER BY i.created_at DESC, i.id DESC
LIMIT :limit
""")

_PROSE = text("""
SELECT i.id AS item_id, v.id AS item_version_id, s.id AS source_id,
       s.name AS source_name, v.type, v.title, v.url, v.published_at,
       v.fetched_at, i.created_at, v.payload, v.payload_brotli
FROM items i
JOIN sources s ON s.id = i.source_id AND s.user_id = i.user_id AND s.user_id = :user_id
JOIN LATERAL (
    SELECT id, type, title, url, published_at, fetched_at, payload, payload_brotli
    FROM item_versions
    WHERE item_id = i.id AND user_id = i.user_id AND user_id = :user_id
    ORDER BY revision DESC LIMIT 1
) v ON true
WHERE i.user_id = :user_id
  AND (NOT CAST(:seen_only AS boolean) OR EXISTS (
    SELECT 1 FROM edition_items seen
    JOIN item_versions printed ON printed.id = seen.item_version_id
      AND printed.user_id = seen.user_id
    WHERE seen.user_id = :user_id AND printed.item_id = i.id
  ))
  AND (CAST(:created_at AS timestamptz) IS NULL OR
       (i.created_at, i.id) < (CAST(:created_at AS timestamptz), CAST(:item_id AS uuid)))
ORDER BY i.created_at DESC, i.id DESC
""")

_META_FIELDS = (
    "item_id",
    "item_version_id",
    "source_id",
    "source_name",
    "type",
    "title",
    "url",
    "published_at",
    "fetched_at",
    "created_at",
)


def _contains(value: object, term: str) -> bool:
    return isinstance(value, str) and term.casefold() in value.casefold()


def _block_matches(block: object, term: str) -> bool:
    if not isinstance(block, dict):
        return False
    kind = block.get("kind")
    if kind in ("paragraph", "heading", "quote", "code"):
        return _contains(block.get("text"), term)
    if kind == "list":
        items = block.get("items")
        return isinstance(items, list) and any(_contains(entry, term) for entry in items)
    return False


def _matches(row: dict[str, Any], terms: list[str]) -> bool:
    payload = row["payload"]
    summary = payload.get("summary")
    body = payload.get("body")
    for term in terms:
        if _contains(row.get("title") or "", term):
            continue
        if _contains(row.get("source_name") or "", term):
            continue
        if _contains(summary, term):
            continue
        if isinstance(body, list) and any(_block_matches(block, term) for block in body):
            continue
        return False
    return True


class ItemSearchRepository(BaseRepository):
    async def search(
        self,
        *,
        terms: list[str],
        limit: int,
        cursor: tuple[datetime, uuid.UUID] | None,
        seen_only: bool = True,
    ) -> list[dict[str, Any]]:
        params = {
            "user_id": self.user_id,
            "limit": limit,
            "seen_only": seen_only,
            "created_at": cursor[0] if cursor else None,
            "item_id": cursor[1] if cursor else None,
        }
        if not terms:
            result = await self.session.execute(_META, params)
            return [dict(row) for row in result.mappings()]
        rows = await self.session.execute(_PROSE, params)
        chosen: list[dict[str, Any]] = []
        for mapping in rows.mappings():
            row: dict[str, Any] = dict(mapping)
            row["payload"] = payload_object(row["payload"], row["payload_brotli"])
            if _matches(row, terms):
                chosen.append({field: row[field] for field in _META_FIELDS})
                if len(chosen) >= limit:
                    break
        return chosen


__all__ = ["ItemSearchRepository"]
