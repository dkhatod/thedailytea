"""User-scoped pool writes: source runs, items, item versions (docs/schema.md §3.3).

`item_versions` is append-only (AGENTS.md invariant): this module inserts
versions and never updates or deletes one. Reading the pool for composition
belongs to the compose service (TASK-DK0003).
"""

from __future__ import annotations

import datetime as dt
import json
import uuid
from collections.abc import Mapping, Sequence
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
                " ORDER BY revision DESC LIMIT 1"
            ),
            {"item_id": item_id, "user_id": self.user_id},
        )
        value = row.scalar_one_or_none()
        return bytes(value) if value is not None else None

    async def resolve_item_ids(
        self, source_id: uuid.UUID, external_ids: Sequence[str]
    ) -> dict[str, uuid.UUID]:
        """The batch twin of `item_id`: identities for every external id,
        created on first sight.

        Two round trips for the whole batch (one `INSERT ... ON CONFLICT`
        for the new ids, one `SELECT` for the rest), not two per id.
        """
        if not external_ids:
            return {}
        inserted = await self._session.execute(
            text(
                "INSERT INTO items (source_id, external_id, user_id)"
                " SELECT :source_id, e.eid, :user_id"
                " FROM unnest(CAST(:external_ids AS text[])) AS e(eid)"
                " ON CONFLICT (source_id, external_id) DO NOTHING"
                " RETURNING external_id, id"
            ),
            {
                "source_id": source_id,
                "external_ids": list(external_ids),
                "user_id": self.user_id,
            },
        )
        out = {m["external_id"]: m["id"] for m in inserted.mappings()}
        missing = [eid for eid in external_ids if eid not in out]
        if missing:
            rows = await self._session.execute(
                text(
                    "SELECT external_id, id FROM items"
                    " WHERE source_id = :source_id AND user_id = :user_id"
                    " AND external_id = ANY(:ids)"
                ),
                {"source_id": source_id, "user_id": self.user_id, "ids": missing},
            )
            out.update({m["external_id"]: m["id"] for m in rows.mappings()})
        return out

    async def latest_hashes(self, item_ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, bytes | None]:
        """The batch twin of `latest_hash`: one `DISTINCT ON` for every id.
        An id with no version is absent, like `latest_hash` answering None."""
        if not item_ids:
            return {}
        rows = await self._session.execute(
            text(
                "SELECT DISTINCT ON (item_id) item_id, content_hash"
                " FROM item_versions"
                " WHERE item_id = ANY(:ids) AND user_id = :user_id"
                " ORDER BY item_id, revision DESC"
            ),
            {"ids": list(item_ids), "user_id": self.user_id},
        )
        return {m["item_id"]: bytes(m["content_hash"]) for m in rows.mappings()}

    async def lock_items(self, item_ids: Sequence[uuid.UUID]) -> None:
        """Lock item rows in stable id order (slice B store serialization).

        Concurrent batch stores for the same items queue here; the second
        re-reads heads under the lock and inserts nothing the winner wrote.
        Locking is per batch, in id order, so two batches cannot deadlock
        by taking items in opposite orders. No network happens under it.
        """
        if not item_ids:
            return
        await self._session.execute(
            text(
                "SELECT id FROM items WHERE id = ANY(:ids) AND user_id = :user_id"
                " ORDER BY id FOR UPDATE"
            ),
            {"ids": list(item_ids), "user_id": self.user_id},
        )

    async def head_revisions(
        self, item_ids: Sequence[uuid.UUID]
    ) -> dict[uuid.UUID, tuple[bytes, int]]:
        """Latest (content_hash, revision) per item, for the locked recheck."""
        if not item_ids:
            return {}
        rows = await self._session.execute(
            text(
                "SELECT DISTINCT ON (item_id) item_id, content_hash, revision"
                " FROM item_versions"
                " WHERE item_id = ANY(:ids) AND user_id = :user_id"
                " ORDER BY item_id, revision DESC"
            ),
            {"ids": list(item_ids), "user_id": self.user_id},
        )
        return {
            m["item_id"]: (bytes(m["content_hash"]), int(m["revision"]))
            for m in rows.mappings()
        }

    async def attempt_is_current(self, fence: tuple[int, str, int]) -> bool:
        """Whether this job attempt still owns its job (slice B stale fence).

        A reaped-and-reclaimed attempt (another worker, or a newer attempt
        number) must store nothing: its fetch is a delayed duplicate of an
        observation the current attempt may already have written.
        """
        job_id, worker, attempt = fence
        found = await self._session.scalar(
            text(
                "SELECT 1 FROM jobs WHERE id = :id AND user_id = :user_id"
                " AND state = 'running' AND locked_by = :worker AND attempts = :attempt"
            ),
            {"id": job_id, "user_id": self.user_id, "worker": worker, "attempt": attempt},
        )
        return found is not None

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
        source_run_id: int | None = None,
    ) -> uuid.UUID:
        row = await self._session.execute(
            text(
                "INSERT INTO item_versions (item_id, user_id, type, schema_version, title, url,"
                " canonical_url, canonical_url_version, published_at, payload,"
                " content_hash, content_hash_version, fetched_at, source_run_id, revision)"
                " VALUES (:item_id, :user_id, :type, :schema_version, :title, :url,"
                " :canonical_url, :canonical_url_version, :published_at,"
                " CAST(:payload AS jsonb), :content_hash, :content_hash_version, :fetched_at,"
                " :source_run_id,"
                " (SELECT COALESCE(MAX(revision), 0) + 1 FROM item_versions"
                "  WHERE item_id = :item_id AND user_id = :user_id))"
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
                "source_run_id": source_run_id,
            },
        )
        return row.scalar_one()

    async def insert_versions(self, rows: Sequence[Mapping[str, Any]]) -> None:
        """The batch twin of `insert_version`: one executemany for the run.

        Rows carry the same fields `insert_version` takes, plus `item_id`; the
        caller has already decided which versions changed. `item_versions`
        stays append-only: this method only inserts.
        """
        if not rows:
            return
        await self._session.execute(
            text(
                "INSERT INTO item_versions (item_id, user_id, type, schema_version, title, url,"
                " canonical_url, canonical_url_version, published_at, payload,"
                " content_hash, content_hash_version, fetched_at, source_run_id, revision)"
                " VALUES (:item_id, :user_id, :type, :schema_version, :title, :url,"
                " :canonical_url, :canonical_url_version, :published_at,"
                " CAST(:payload AS jsonb), :content_hash, :content_hash_version, :fetched_at,"
                " :source_run_id, :revision)"
            ),
            [
                {**row, "user_id": self.user_id, "payload": json.dumps(row["payload"], default=str)}
                for row in rows
            ],
        )
