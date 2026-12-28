"""Owned latest-version search and printed-membership filtering."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import RowMapping, text

from app.repositories.base import BaseRepository

_LIST_SQL = text("""
WITH page AS (
  SELECT i.id AS item_id, i.created_at
  FROM items i
  WHERE i.user_id = :user_id
    AND EXISTS (
      SELECT 1 FROM item_versions printed
      JOIN edition_items seen ON seen.item_version_id = printed.id
        AND seen.user_id = printed.user_id
      WHERE printed.item_id = i.id AND printed.user_id = :user_id
    )
    AND (CAST(:created_at AS timestamptz) IS NULL OR
         (i.created_at, i.id) < (CAST(:created_at AS timestamptz), CAST(:item_id AS uuid)))
  ORDER BY i.created_at DESC, i.id DESC
  LIMIT :limit
)
SELECT i.id AS item_id, v.id AS item_version_id, s.id AS source_id,
       s.name AS source_name, v.type, v.title, v.url, v.published_at,
       v.fetched_at, i.created_at
FROM page p
JOIN items i ON i.id = p.item_id AND i.user_id = :user_id
JOIN sources s ON s.id = i.source_id AND s.user_id = i.user_id AND s.user_id = :user_id
JOIN LATERAL (
  SELECT id, type, title, url, published_at, fetched_at
  FROM item_versions
  WHERE item_id = i.id AND user_id = i.user_id AND user_id = :user_id
  ORDER BY revision DESC LIMIT 1
) v ON true
ORDER BY p.created_at DESC, p.item_id DESC
""")

_LIST_UNSEEN_SQL = text("""
WITH page AS (
  SELECT i.id AS item_id, i.created_at
  FROM items i
  WHERE i.user_id = :user_id
    AND (CAST(:created_at AS timestamptz) IS NULL OR
         (i.created_at, i.id) < (CAST(:created_at AS timestamptz), CAST(:item_id AS uuid)))
  ORDER BY i.created_at DESC, i.id DESC
  LIMIT :limit
)
SELECT i.id AS item_id, v.id AS item_version_id, s.id AS source_id,
       s.name AS source_name, v.type, v.title, v.url, v.published_at,
       v.fetched_at, i.created_at
FROM page p
JOIN items i ON i.id = p.item_id AND i.user_id = :user_id
JOIN sources s ON s.id = i.source_id AND s.user_id = i.user_id AND s.user_id = :user_id
JOIN LATERAL (
  SELECT id, type, title, url, published_at, fetched_at
  FROM item_versions
  WHERE item_id = i.id AND user_id = i.user_id AND user_id = :user_id
  ORDER BY revision DESC LIMIT 1
) v ON true
ORDER BY p.created_at DESC, p.item_id DESC
""")

_PROBE_SQL = text("""
WITH recent AS (
  SELECT i.id AS item_id, i.created_at
  FROM items i
  WHERE i.user_id = :user_id
    AND (CAST(:created_at AS timestamptz) IS NULL OR
         (i.created_at, i.id) < (CAST(:created_at AS timestamptz), CAST(:item_id AS uuid)))
  ORDER BY i.created_at DESC, i.id DESC
  LIMIT :window
)
SELECT i.id AS item_id, v.id AS item_version_id, s.id AS source_id,
       s.name AS source_name, v.type, v.title, v.url, v.published_at,
       v.fetched_at, i.created_at
FROM recent r
JOIN items i ON i.id = r.item_id AND i.user_id = :user_id
JOIN sources s ON s.id = i.source_id AND s.user_id = i.user_id AND s.user_id = :user_id
JOIN LATERAL (
  SELECT id, type, title, url, published_at, fetched_at, search_text
  FROM item_versions
  WHERE item_id = i.id AND user_id = i.user_id AND user_id = :user_id
  ORDER BY revision DESC LIMIT 1
) v ON true
WHERE EXISTS (
      SELECT 1 FROM item_versions printed
      JOIN edition_items seen ON seen.item_version_id = printed.id
        AND seen.user_id = printed.user_id
      WHERE printed.item_id = i.id AND printed.user_id = :user_id
    )
  AND NOT EXISTS (
    SELECT 1 FROM unnest(CAST(:patterns AS text[])) AS term(pattern)
    WHERE NOT coalesce((
      v.search_text ILIKE term.pattern ESCAPE '\\'
      OR s.name ILIKE term.pattern ESCAPE '\\'
    ), false)
  )
ORDER BY r.created_at DESC, r.item_id DESC
LIMIT :limit
""")

_PROBE_UNSEEN_SQL = text("""
WITH recent AS (
  SELECT i.id AS item_id, i.created_at
  FROM items i
  WHERE i.user_id = :user_id
    AND (CAST(:created_at AS timestamptz) IS NULL OR
         (i.created_at, i.id) < (CAST(:created_at AS timestamptz), CAST(:item_id AS uuid)))
  ORDER BY i.created_at DESC, i.id DESC
  LIMIT :window
)
SELECT i.id AS item_id, v.id AS item_version_id, s.id AS source_id,
       s.name AS source_name, v.type, v.title, v.url, v.published_at,
       v.fetched_at, i.created_at
FROM recent r
JOIN items i ON i.id = r.item_id AND i.user_id = :user_id
JOIN sources s ON s.id = i.source_id AND s.user_id = i.user_id AND s.user_id = :user_id
JOIN LATERAL (
  SELECT id, type, title, url, published_at, fetched_at, search_text
  FROM item_versions
  WHERE item_id = i.id AND user_id = i.user_id AND user_id = :user_id
  ORDER BY revision DESC LIMIT 1
) v ON true
WHERE true
  AND NOT EXISTS (
    SELECT 1 FROM unnest(CAST(:patterns AS text[])) AS term(pattern)
    WHERE NOT coalesce((
      v.search_text ILIKE term.pattern ESCAPE '\\'
      OR s.name ILIKE term.pattern ESCAPE '\\'
    ), false)
  )
ORDER BY r.created_at DESC, r.item_id DESC
LIMIT :limit
""")

_SAMPLE_SQL = text("""
WITH recent AS (
  SELECT i.id AS item_id, i.created_at
  FROM items i
  WHERE i.user_id = :user_id
    AND (CAST(:created_at AS timestamptz) IS NULL OR
         (i.created_at, i.id) < (CAST(:created_at AS timestamptz), CAST(:item_id AS uuid)))
  ORDER BY i.created_at DESC, i.id DESC
  LIMIT :window
),
latest AS (
  SELECT r.item_id, v.search_text, s.name AS source_name
  FROM recent r
  JOIN items i ON i.id = r.item_id AND i.user_id = :user_id
  JOIN sources s ON s.id = i.source_id AND s.user_id = i.user_id AND s.user_id = :user_id
  JOIN LATERAL (
    SELECT search_text
    FROM item_versions
    WHERE item_id = i.id AND user_id = i.user_id AND user_id = :user_id
    ORDER BY revision DESC LIMIT 1
  ) v ON true
)
SELECT t.n, count(*) AS matches
FROM latest
CROSS JOIN unnest(CAST(:patterns AS text[])) WITH ORDINALITY AS t(pattern, n)
WHERE latest.search_text ILIKE t.pattern ESCAPE '\\'
   OR latest.source_name ILIKE t.pattern ESCAPE '\\'
GROUP BY t.n
""")

_SEARCH_SQL = text("""
WITH term_matches AS (
  SELECT v.item_id AS id
  FROM item_versions v
  WHERE v.user_id = :user_id
    AND v.search_text ILIKE :driver_pattern ESCAPE '\\'
  UNION
  SELECT i.id
  FROM items i
  JOIN sources s ON s.id = i.source_id AND s.user_id = i.user_id
  WHERE i.user_id = :user_id
    AND s.name ILIKE :driver_pattern ESCAPE '\\'
),
candidates AS (
  SELECT DISTINCT id AS item_id FROM term_matches
),
page AS (
  SELECT i.id AS item_id, i.created_at
  FROM candidates c
  JOIN items i ON i.id = c.item_id AND i.user_id = :user_id
  JOIN sources s ON s.id = i.source_id AND s.user_id = i.user_id AND s.user_id = :user_id
  JOIN LATERAL (
    SELECT search_text
    FROM item_versions
    WHERE item_id = i.id AND user_id = i.user_id AND user_id = :user_id
    ORDER BY revision DESC LIMIT 1
  ) v ON true
  WHERE EXISTS (
      SELECT 1 FROM item_versions printed
      JOIN edition_items seen ON seen.item_version_id = printed.id
        AND seen.user_id = printed.user_id
      WHERE printed.item_id = i.id AND printed.user_id = :user_id
    )
    AND (CAST(:created_at AS timestamptz) IS NULL OR
         (i.created_at, i.id) < (CAST(:created_at AS timestamptz), CAST(:item_id AS uuid)))
    AND NOT EXISTS (
      SELECT 1 FROM unnest(CAST(:patterns AS text[])) AS term(pattern)
      WHERE NOT coalesce((
        v.search_text ILIKE term.pattern ESCAPE '\\'
        OR s.name ILIKE term.pattern ESCAPE '\\'
      ), false)
    )
  ORDER BY i.created_at DESC, i.id DESC
  LIMIT :limit
)
SELECT i.id AS item_id, v.id AS item_version_id, s.id AS source_id,
       s.name AS source_name, v.type, v.title, v.url, v.published_at,
       v.fetched_at, i.created_at
FROM page p
JOIN items i ON i.id = p.item_id AND i.user_id = :user_id
JOIN sources s ON s.id = i.source_id AND s.user_id = i.user_id AND s.user_id = :user_id
JOIN LATERAL (
  SELECT id, type, title, url, published_at, fetched_at
  FROM item_versions
  WHERE item_id = i.id AND user_id = i.user_id AND user_id = :user_id
  ORDER BY revision DESC LIMIT 1
) v ON true
ORDER BY p.created_at DESC, p.item_id DESC
""")

_SEARCH_UNSEEN_SQL = text("""
WITH term_matches AS (
  SELECT v.item_id AS id
  FROM item_versions v
  WHERE v.user_id = :user_id
    AND v.search_text ILIKE :driver_pattern ESCAPE '\\'
  UNION
  SELECT i.id
  FROM items i
  JOIN sources s ON s.id = i.source_id AND s.user_id = i.user_id
  WHERE i.user_id = :user_id
    AND s.name ILIKE :driver_pattern ESCAPE '\\'
),
candidates AS (
  SELECT DISTINCT id AS item_id FROM term_matches
),
page AS (
  SELECT i.id AS item_id, i.created_at
  FROM candidates c
  JOIN items i ON i.id = c.item_id AND i.user_id = :user_id
  JOIN sources s ON s.id = i.source_id AND s.user_id = i.user_id AND s.user_id = :user_id
  JOIN LATERAL (
    SELECT search_text
    FROM item_versions
    WHERE item_id = i.id AND user_id = i.user_id AND user_id = :user_id
    ORDER BY revision DESC LIMIT 1
  ) v ON true
  WHERE true
    AND (CAST(:created_at AS timestamptz) IS NULL OR
         (i.created_at, i.id) < (CAST(:created_at AS timestamptz), CAST(:item_id AS uuid)))
    AND NOT EXISTS (
      SELECT 1 FROM unnest(CAST(:patterns AS text[])) AS term(pattern)
      WHERE NOT coalesce((
        v.search_text ILIKE term.pattern ESCAPE '\\'
        OR s.name ILIKE term.pattern ESCAPE '\\'
      ), false)
    )
  ORDER BY i.created_at DESC, i.id DESC
  LIMIT :limit
)
SELECT i.id AS item_id, v.id AS item_version_id, s.id AS source_id,
       s.name AS source_name, v.type, v.title, v.url, v.published_at,
       v.fetched_at, i.created_at
FROM page p
JOIN items i ON i.id = p.item_id AND i.user_id = :user_id
JOIN sources s ON s.id = i.source_id AND s.user_id = i.user_id AND s.user_id = :user_id
JOIN LATERAL (
  SELECT id, type, title, url, published_at, fetched_at
  FROM item_versions
  WHERE item_id = i.id AND user_id = i.user_id AND user_id = :user_id
  ORDER BY revision DESC LIMIT 1
) v ON true
ORDER BY p.created_at DESC, p.item_id DESC
""")

_PROBE_FACTOR = 6
_MIN_PROBE_WINDOW = 64
_SAMPLE_FACTOR = 2
_MIN_SAMPLE_WINDOW = 32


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
        params = {
            "user_id": self.user_id,
            "created_at": cursor[0] if cursor else None,
            "item_id": cursor[1] if cursor else None,
            "limit": limit,
        }
        if not patterns:
            if seen_only:
                result = await self.session.execute(_LIST_SQL, params)
            else:
                result = await self.session.execute(_LIST_UNSEEN_SQL, params)
            return list(result.mappings())
        window = max(_MIN_PROBE_WINDOW, limit * _PROBE_FACTOR)
        probe_params = {**params, "patterns": patterns, "window": window}
        if seen_only:
            probe = await self.session.execute(_PROBE_SQL, probe_params)
        else:
            probe = await self.session.execute(_PROBE_UNSEEN_SQL, probe_params)
        rows = list(probe.mappings())
        if len(rows) == limit:
            return rows
        driver = 0
        if len(patterns) > 1:
            sample_window = max(_MIN_SAMPLE_WINDOW, limit * _SAMPLE_FACTOR)
            sample = await self.session.execute(
                _SAMPLE_SQL, {**probe_params, "window": sample_window}
            )
            counts = {row["n"]: row["matches"] for row in sample.mappings()}
            driver = min(range(len(patterns)), key=lambda index: counts.get(index + 1, 0))
        search_params = {**params, "patterns": patterns, "driver_pattern": patterns[driver]}
        if seen_only:
            result = await self.session.execute(_SEARCH_SQL, search_params)
        else:
            result = await self.session.execute(_SEARCH_UNSEEN_SQL, search_params)
        return list(result.mappings())
