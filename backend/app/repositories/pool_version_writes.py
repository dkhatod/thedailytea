"""Pool version row writes: payloads compressed losslessly when smaller."""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Mapping, Sequence
from typing import Any

from sqlalchemy import text

from app.repositories.item_payload import payload_storage

_INSERT_ONE = text(
    "INSERT INTO item_versions (item_id, user_id, type, schema_version, title, url,"
    " canonical_url, canonical_url_version, published_at, payload, payload_brotli,"
    " content_hash, content_hash_version, fetched_at, source_run_id, revision)"
    " VALUES (:item_id, :user_id, :type, :schema_version, :title, :url,"
    " :canonical_url, :canonical_url_version, :published_at,"
    " CAST(:payload AS jsonb), :payload_brotli, :content_hash, :content_hash_version,"
    " :fetched_at, :source_run_id,"
    " (SELECT COALESCE(MAX(revision), 0) + 1 FROM item_versions"
    "  WHERE item_id = :item_id AND user_id = :user_id))"
    " RETURNING id"
)

_INSERT_BATCH = text(
    "INSERT INTO item_versions (item_id, user_id, type, schema_version, title, url,"
    " canonical_url, canonical_url_version, published_at, payload, payload_brotli,"
    " content_hash, content_hash_version, fetched_at, source_run_id, revision)"
    " VALUES (:item_id, :user_id, :type, :schema_version, :title, :url,"
    " :canonical_url, :canonical_url_version, :published_at,"
    " CAST(:payload AS jsonb), :payload_brotli, :content_hash, :content_hash_version,"
    " :fetched_at, :source_run_id, :revision)"
)


class PoolVersionWrites:
    _session: Any
    user_id: uuid.UUID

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
        payload: Mapping[str, Any],
        content_hash: bytes,
        content_hash_version: int,
        fetched_at: dt.datetime,
        source_run_id: int | None = None,
    ) -> uuid.UUID:
        plain, packed = payload_storage(payload)
        row = await self._session.execute(
            _INSERT_ONE,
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
                "payload": plain,
                "payload_brotli": packed,
                "content_hash": content_hash,
                "content_hash_version": content_hash_version,
                "fetched_at": fetched_at,
                "source_run_id": source_run_id,
            },
        )
        return row.scalar_one()

    async def insert_versions(self, rows: Sequence[Mapping[str, Any]]) -> None:
        if not rows:
            return
        values = []
        for row in rows:
            plain, packed = payload_storage(row["payload"])
            values.append(
                {
                    **row,
                    "user_id": self.user_id,
                    "payload": plain,
                    "payload_brotli": packed,
                }
            )
        await self._session.execute(_INSERT_BATCH, values)
