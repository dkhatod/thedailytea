"""Owned immutable content; exact and explicitly latest-saved reads (ADR-0027)."""

from __future__ import annotations

import uuid

from sqlalchemy import Select, select

from app.core.item_versions import ItemVersion, ItemVersionNotFound
from app.models import item_versions
from app.repositories.base import BaseRepository
from app.repositories.item_payload import payload_object

_COLUMNS = (
    item_versions.c.id.label("item_version_id"),
    item_versions.c.item_id,
    item_versions.c.type,
    item_versions.c.title,
    item_versions.c.url,
    item_versions.c.published_at,
    item_versions.c.payload,
    item_versions.c.payload_brotli,
)


class ItemVersionRead(BaseRepository):
    async def get(self, version_id: uuid.UUID) -> ItemVersion:
        return await self._read(
            select(*_COLUMNS).where(
                item_versions.c.user_id == self.user_id,
                item_versions.c.id == version_id,
            )
        )

    async def latest_for_item(self, item_id: uuid.UUID) -> ItemVersion:
        return await self._read(
            select(*_COLUMNS)
            .where(
                item_versions.c.user_id == self.user_id,
                item_versions.c.item_id == item_id,
            )
            .order_by(item_versions.c.revision.desc())
            .limit(1)
        )

    async def require_owned(self, version_id: uuid.UUID) -> None:
        """Annotation operations need ownership, not another copy of the body."""
        result = await self._session.execute(
            select(item_versions.c.id).where(
                item_versions.c.user_id == self.user_id,
                item_versions.c.id == version_id,
            )
        )
        if result.scalar_one_or_none() is None:
            raise ItemVersionNotFound()

    async def _read(self, statement: Select) -> ItemVersion:
        result = await self.session.execute(statement)
        row = result.mappings().first()
        if row is None:
            raise ItemVersionNotFound()
        return ItemVersion(
            item_version_id=row["item_version_id"],
            item_id=row["item_id"],
            type=row["type"],
            title=row["title"],
            url=row["url"],
            published_at=row["published_at"],
            payload=payload_object(row["payload"], row["payload_brotli"]),
        )
