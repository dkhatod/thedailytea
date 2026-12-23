"""Which pictures a reader may have: the item, and the url it actually holds."""

from __future__ import annotations

import json
import uuid

from sqlalchemy import text

from app.repositories.base import BaseRepository
from app.repositories.item_payload import payload_object


class PictureScopeRepo(BaseRepository):
    """Whether one of this reader's items holds a picture at a given url."""

    async def holds(self, *, item_id: uuid.UUID, url: str) -> bool:
        rows = await self.session.execute(
            text(
                "SELECT v.payload, v.payload_brotli FROM item_versions v"
                " JOIN items i ON i.id = v.item_id"
                " WHERE i.id = :item AND i.user_id = :user_id"
            ),
            {"item": item_id, "user_id": self.user_id},
        )
        for payload, packed in rows:
            decoded = payload_object(payload, packed)
            if url in json.dumps(decoded, ensure_ascii=False):
                return True
        return False

    async def payloads(self, *, item_id: uuid.UUID) -> list[dict]:
        rows = await self.session.execute(
            text(
                "SELECT v.payload, v.payload_brotli FROM item_versions v"
                " JOIN items i ON i.id = v.item_id"
                " WHERE i.id = :item AND i.user_id = :user_id"
                " ORDER BY v.revision DESC"
            ),
            {"item": item_id, "user_id": self.user_id},
        )
        return [payload_object(payload, packed) for payload, packed in rows]


__all__ = ["PictureScopeRepo"]
