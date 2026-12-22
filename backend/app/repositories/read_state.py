"""What a reader's read rows say back, and the clears that remove them (ADR-0014).

The state side of `app.repositories.reads`: ownership (foreign is 404, never
403), the opens one paper lists, and the clears with the generation that fences
an in-flight act out. `ReadRepository` inherits this and adds the act write.
"""

from __future__ import annotations

import uuid

from sqlalchemy import text

from app.repositories.base import BaseRepository
from app.repositories.reader_lock import lock_reader_exclusive

#: `Forget what I opened` clears reads, passes *and* depth. A row left with no fact goes, so the
#: statement never writes a row the record would refuse; a page seen and a dismissal are the
#: reader's asks, so they survive.
_FORGET_EMPTY = text(
    """DELETE FROM item_reads
       WHERE user_id = :user_id AND seen_at IS NULL AND dismissed_at IS NULL"""
)

_FORGET_READING = text(
    """UPDATE item_reads
       SET read_at = NULL, passed_at = NULL, depth_bp = 0
       WHERE user_id = :user_id"""
)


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

    async def generation(self, scope_key: str = "user") -> int:
        """This reader's current clearing generation for one scope (slice D).

        Scopes are `user` (reader-wide forgets) and `paper:<paper_id>`
        (per-paper forgets): a paper forget bumps only its own scope, so
        other papers' in-flight acts are never fenced by it (QA D4).
        """
        value = await self._session.scalar(
            text(
                "SELECT generation FROM read_clearings"
                " WHERE user_id = :user_id AND scope_key = :scope_key"
            ),
            {"user_id": self._user_id, "scope_key": scope_key},
        )
        return int(value) if value is not None else 0

    async def _bump_generation(self, scope_key: str = "user") -> None:
        await self._session.execute(
            text(
                "INSERT INTO read_clearings (user_id, scope_key, generation, cleared_at)"
                " VALUES (:user_id, :scope_key, 1, now())"
                " ON CONFLICT (user_id, scope_key) DO UPDATE SET"
                " generation = read_clearings.generation + 1, cleared_at = now()"
            ),
            {"user_id": self._user_id, "scope_key": scope_key},
        )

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

    async def forget(self) -> None:
        """Forget what the reader opened: reads, depth and passes. Dismissals survive.

        The empty rows go before the update, not after: a row whose only act was an open has no
        fact left once the reading is cleared, and `item_reads_act_check` would refuse to keep it.
        """
        await lock_reader_exclusive(self._session, user_id=self._user_id)
        await self._session.execute(_FORGET_EMPTY, {"user_id": self._user_id})
        await self._session.execute(_FORGET_READING, {"user_id": self._user_id})
        # Same transaction: any act write still carrying the pre-forget
        # generation is fenced out by `record` from here on (slice D).
        await self._bump_generation()
