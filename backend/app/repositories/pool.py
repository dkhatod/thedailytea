"""User-scoped pool writes: source runs, items, item versions (docs/schema.md §3.3).

`item_versions` is append-only (AGENTS.md invariant): this module inserts
versions and never updates or deletes one. Reading the pool for composition
belongs to the compose service (TASK-DK0003).
"""

from __future__ import annotations

import datetime as dt
import json
import uuid
from typing import Any

from sqlalchemy import text

from app.repositories.base import BaseRepository


class PoolRepository(BaseRepository):
    # --- source_runs -------------------------------------------------------

    async def start_run(self, source_id: uuid.UUID, *, started_at: dt.datetime) -> int:
        row = await self._session.execute(
            text(
                "INSERT INTO source_runs (source_id, user_id, started_at, status)"
                " VALUES (:source_id, :user_id, :started_at, 'running') RETURNING id"
            ),
            {"source_id": source_id, "user_id": self.user_id, "started_at": started_at},
        )
        return row.scalar_one()

    async def finish_run(
        self,
        run_id: int,
        *,
        status: str,
        finished_at: dt.datetime,
        duration_ms: int,
        items_seen: int = 0,
        items_new: int = 0,
        items_invalid: int = 0,
        error_code: str | None = None,
        error_detail: str | None = None,
    ) -> None:
        await self._session.execute(
            text(
                "UPDATE source_runs SET status = :status, finished_at = :finished_at,"
                " duration_ms = :duration_ms, items_seen = :seen, items_new = :new,"
                " items_invalid = :invalid, error_code = :error_code,"
                " error_detail = :error_detail"
                " WHERE id = :id AND user_id = :user_id"
            ),
            {
                "id": run_id,
                "user_id": self.user_id,
                "status": status,
                "finished_at": finished_at,
                "duration_ms": duration_ms,
                "seen": items_seen,
                "new": items_new,
                "invalid": items_invalid,
                "error_code": error_code,
                "error_detail": error_detail,
            },
        )

    # --- items and versions -----------------------------------------------

    async def item_id(self, source_id: uuid.UUID, external_id: str) -> uuid.UUID:
        """The stable identity for `(source, external_id)`, created on first sight."""
        inserted = await self._session.execute(
            text(
                "INSERT INTO items (source_id, external_id, user_id)"
                " VALUES (:source_id, :external_id, :user_id)"
                " ON CONFLICT (source_id, external_id) DO NOTHING RETURNING id"
            ),
            {"source_id": source_id, "external_id": external_id, "user_id": self.user_id},
        )
        new_id = inserted.scalar_one_or_none()
        if new_id is not None:
            return new_id
        existing = await self._session.execute(
            text(
                "SELECT id FROM items"
                " WHERE source_id = :source_id AND external_id = :external_id"
                " AND user_id = :user_id"
            ),
            {"source_id": source_id, "external_id": external_id, "user_id": self.user_id},
        )
        return existing.scalar_one()

    async def latest_hash(self, item_id: uuid.UUID) -> bytes | None:
        row = await self._session.execute(
            text(
                "SELECT content_hash FROM item_versions"
                " WHERE item_id = :item_id AND user_id = :user_id"
                " ORDER BY fetched_at DESC, id DESC LIMIT 1"
            ),
            {"item_id": item_id, "user_id": self.user_id},
        )
        value = row.scalar_one_or_none()
        return bytes(value) if value is not None else None

    async def insert_version(
        self,
        *,
        item_id: uuid.UUID,
        type: str,
        schema_version: int,
        title: str | None,
        url: str | None,
        canonical_url: str | None,
        canonical_url_version: int | None,
        published_at: dt.datetime | None,
        payload: dict[str, Any],
        content_hash: bytes,
        content_hash_version: int,
        fetched_at: dt.datetime,
    ) -> uuid.UUID:
        row = await self._session.execute(
            text(
                "INSERT INTO item_versions (item_id, user_id, type, schema_version, title, url,"
                " canonical_url, canonical_url_version, published_at, payload,"
                " content_hash, content_hash_version, fetched_at)"
                " VALUES (:item_id, :user_id, :type, :schema_version, :title, :url,"
                " :canonical_url, :canonical_url_version, :published_at,"
                " CAST(:payload AS jsonb), :content_hash, :content_hash_version, :fetched_at)"
                " RETURNING id"
            ),
            {
                "item_id": item_id,
                "user_id": self.user_id,
                "type": type,
                "schema_version": schema_version,
                "title": title,
                "url": url,
                "canonical_url": canonical_url,
                "canonical_url_version": canonical_url_version,
                "published_at": published_at,
                "payload": json.dumps(payload, default=str),
                "content_hash": content_hash,
                "content_hash_version": content_hash_version,
                "fetched_at": fetched_at,
            },
        )
        return row.scalar_one()
