"""Read state, scoped to the reader (ADR-0014).

Marking uses INSERT ... SELECT over `edition_items`, so an item that is not on
that reader's edition cannot be recorded at all — the check is the statement, not
a race between a check and a write.
"""

from __future__ import annotations

import uuid

from sqlalchemy import text

from app.repositories.base import BaseRepository


class ReadRepository(BaseRepository):
    async def edition_exists(self, edition_id: uuid.UUID) -> bool:
        row = await self._session.execute(
            text("SELECT 1 FROM editions WHERE id = :edition_id AND user_id = :user_id"),
            {"edition_id": edition_id, "user_id": self._user_id},
        )
        return row.first() is not None

    async def list_for_edition(self, edition_id: uuid.UUID) -> list[uuid.UUID]:
        rows = await self._session.execute(
            text(
                """SELECT item_id FROM item_reads
                   WHERE user_id = :user_id AND edition_id = :edition_id
                   ORDER BY read_at"""
            ),
            {"user_id": self._user_id, "edition_id": edition_id},
        )
        return [record[0] for record in rows]

    async def mark(self, edition_id: uuid.UUID, item_id: uuid.UUID) -> bool:
        """True when the item is on the reader's edition (whether or not new).

        The insert selects from `edition_items`, so an item that is not on this
        edition cannot be recorded: the check and the write are one statement,
        with no gap for a race to sit in.
        """
        if not await self.edition_exists(edition_id):
            return False
        await self._session.execute(
            text(
                """INSERT INTO item_reads (user_id, edition_id, item_id)
                   SELECT :user_id, ei.edition_id, v.item_id
                   FROM edition_items ei
                   JOIN item_versions v ON v.id = ei.item_version_id
                   WHERE ei.edition_id = :edition_id AND v.item_id = :item_id
                     AND ei.user_id = :user_id
                   ON CONFLICT (user_id, edition_id, item_id) DO NOTHING"""
            ),
            {"user_id": self._user_id, "edition_id": edition_id, "item_id": item_id},
        )
        listed = await self.list_for_edition(edition_id)
        return item_id in listed

    async def unmark(self, edition_id: uuid.UUID, item_id: uuid.UUID) -> bool:
        if not await self.edition_exists(edition_id):
            return False
        await self._session.execute(
            text(
                """DELETE FROM item_reads
                   WHERE user_id = :user_id AND edition_id = :edition_id
                     AND item_id = :item_id"""
            ),
            {"user_id": self._user_id, "edition_id": edition_id, "item_id": item_id},
        )
        return True
