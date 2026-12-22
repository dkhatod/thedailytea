"""Owned latest-version search and printed-membership filtering."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import RowMapping, text

from app.repositories.base import BaseRepository

# ponytail: this scans candidate prose; measure before adding native indexing.
_SEARCH = text("""
SELECT i.id AS item_id, v.id AS item_version_id, s.id AS source_id,
       s.name AS source_name, v.type, v.title, v.url, v.published_at,
       v.fetched_at, i.created_at
FROM items i
JOIN sources s ON s.id = i.source_id AND s.user_id = i.user_id AND s.user_id = :user_id
JOIN LATERAL (
    SELECT id, type, title, url, published_at, fetched_at, payload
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
  AND NOT EXISTS (
    SELECT 1 FROM unnest(CAST(:patterns AS text[])) AS term(pattern)
    WHERE NOT coalesce((
      coalesce(v.title, '') ILIKE term.pattern ESCAPE '\\'
      OR s.name ILIKE term.pattern ESCAPE '\\'
      OR (jsonb_typeof(v.payload->'summary') = 'string'
          AND v.payload->>'summary' ILIKE term.pattern ESCAPE '\\')
      OR EXISTS (
        SELECT 1 FROM jsonb_array_elements(
          CASE WHEN jsonb_typeof(v.payload->'body') = 'array'
               THEN v.payload->'body' ELSE '[]'::jsonb END
        ) AS block(value)
        WHERE (block.value->>'kind' IN ('paragraph', 'heading', 'quote', 'code')
               AND jsonb_typeof(block.value->'text') = 'string'
               AND block.value->>'text' ILIKE term.pattern ESCAPE '\\')
           OR (block.value->>'kind' = 'list' AND EXISTS (
             SELECT 1 FROM jsonb_array_elements(
               CASE WHEN jsonb_typeof(block.value->'items') = 'array'
                    THEN block.value->'items' ELSE '[]'::jsonb END
             ) AS entry(value)
             WHERE jsonb_typeof(entry.value) = 'string'
               AND entry.value #>> '{}' ILIKE term.pattern ESCAPE '\\'
           ))
      )
    ), false)
  )
ORDER BY i.created_at DESC, i.id DESC
LIMIT :limit
""")


class ItemSearchRepository(BaseRepository):
    async def search(
        self,
        *,
        terms: list[str],
        limit: int,
        cursor: tuple[datetime, uuid.UUID] | None,
        seen_only: bool = True,
    ) -> list[RowMapping]:
        patterns = [
            "%" + term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            for term in terms
        ]
        result = await self.session.execute(
            _SEARCH,
            {
                "user_id": self.user_id,
                "patterns": patterns,
                "limit": limit,
                "seen_only": seen_only,
                "created_at": cursor[0] if cursor else None,
                "item_id": cursor[1] if cursor else None,
            },
        )
        return list(result.mappings())
