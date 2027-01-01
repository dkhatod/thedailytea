"""What a reader's read rows say back, and the clears that remove them (ADR-0014).

The state side of `app.repositories.reads`: whether the edition exists for this
reader (a foreign one is not found — 404, never 403), the opens one paper
lists, the one mark clear, and the per-paper clearing generation that fences an
in-flight act out. `ReadRepository` inherits this and adds the one monotonic
merge that writes the state.
"""

from __future__ import annotations

import uuid

from sqlalchemy import text

from app.repositories.base import BaseRepository


class ReadStateRepository(BaseRepository):
    async def edition_exists(self, edition_id: uuid.UUID) -> bool:
        row = await self._session.execute(
            text("SELECT 1 FROM editions WHERE id = :edition_id AND user_id = :user_id"),
            {"edition_id": edition_id, "user_id": self._user_id},
        )
        return row.first() is not None

    async def list_for_edition(self, edition_id: uuid.UUID) -> list[uuid.UUID]:
        """The items this reader opened of that edition.

        A row that exists because a page was seen unopened is not an open, so `read_at` is the
        filter: `read_at IS NOT NULL`, or a pass would show as a read (amendment 1 §3.2).
        """
        rows = await self._session.execute(
            text(
                """SELECT item_id FROM item_reads
                   WHERE user_id = :user_id AND edition_id = :edition_id
                     AND read_at IS NOT NULL
                   ORDER BY read_at"""
            ),
            {"user_id": self._user_id, "edition_id": edition_id},
        )
        return [record[0] for record in rows]

    async def generation(self, scope_key: str) -> int:
        """This reader's current clearing generation for one `paper:<paper_id>` scope.

        A paper forget bumps only its own scope, so other papers' in-flight acts
        are never fenced by it (QA D4).
        """
        value = await self._session.scalar(
            text(
                "SELECT generation FROM read_clearings"
                " WHERE user_id = :user_id AND scope_key = :scope_key"
            ),
            {"user_id": self._user_id, "scope_key": scope_key},
        )
        return int(value) if value is not None else 0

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
