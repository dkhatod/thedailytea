"""Read state, scoped to the reader (ADR-0014, ADR-0096 amendment 1 §2-§4).

Every act is one monotonic merge into (reader, edition, item), scoped through
`edition_items` (foreign edition 404). An act locks the reader row `FOR SHARE` and
checks both clearing generations (missing is 0); a forget locks it `FOR UPDATE`, so a
delayed old-generation write cannot resurrect cleared history.
"""

from __future__ import annotations

import uuid

from sqlalchemy import text

from app.repositories.read_state import ReadStateRepository
from app.repositories.reader_lock import lock_reader_shared

#: One act on one printed piece, as the record stores it. `depth_bp=None` states no depth.
_RECORD = text(
    """WITH target AS (
           -- DISTINCT: one version may print in two sections (front + latest);
           -- the read row is per item, and duplicate conflict rows would raise
           -- CardinalityViolation instead of recording the act (QA D1).
           SELECT DISTINCT ei.edition_id, v.item_id
           FROM edition_items ei
           JOIN item_versions v ON v.id = ei.item_version_id
           WHERE ei.edition_id = :edition_id AND v.item_id = :item_id
             AND ei.user_id = :user_id
       ), recorded AS (
           INSERT INTO item_reads (user_id, edition_id, item_id, read_at, seen_at, passed_at,
                                   depth_bp, dismissed_at)
           SELECT :user_id, t.edition_id, t.item_id,
                  CASE WHEN :opened THEN now() END,
                  CASE WHEN :seen THEN now() END,
                  CASE WHEN :passed THEN now() END,
                  CASE WHEN :opened THEN COALESCE(:depth_bp, 0) ELSE 0 END,
                  CASE WHEN :dismissed THEN now() END
           FROM target t
           -- Depth extends a record that already accrues; it never creates one. A depth write
           -- that arrives before its open is dropped here rather than raised by
           -- `item_reads_act_check`, and the client re-sends the depth when the article closes.
           WHERE :opened OR :seen OR :passed OR :dismissed
           ON CONFLICT (user_id, edition_id, item_id) DO UPDATE SET
               read_at      = COALESCE(item_reads.read_at, EXCLUDED.read_at),
               seen_at      = COALESCE(item_reads.seen_at, EXCLUDED.seen_at),
               passed_at    = COALESCE(item_reads.passed_at, EXCLUDED.passed_at),
               depth_bp     = GREATEST(item_reads.depth_bp, EXCLUDED.depth_bp),
               dismissed_at = COALESCE(item_reads.dismissed_at, EXCLUDED.dismissed_at)
           RETURNING 1
       )
       SELECT EXISTS (SELECT 1 FROM target) AS on_edition"""
)


_EDITION_PAPER = text("SELECT paper_id FROM editions WHERE id = :edition_id AND user_id = :user_id")

_ON_EDITION = text(
    "SELECT EXISTS (SELECT 1 FROM edition_items ei"
    " JOIN item_versions v ON v.id = ei.item_version_id AND v.user_id = ei.user_id"
    " WHERE ei.edition_id = :edition_id AND ei.user_id = :user_id AND v.item_id = :item_id)"
)


class ReadRepository(ReadStateRepository):
    async def _item_on_edition(self, edition_id: uuid.UUID, item_id: uuid.UUID) -> bool:
        value = await self._session.scalar(
            _ON_EDITION,
            {"user_id": self._user_id, "edition_id": edition_id, "item_id": item_id},
        )
        return bool(value)

    async def record(
        self,
        edition_id: uuid.UUID,
        item_id: uuid.UUID,
        *,
        opened: bool = False,
        seen: bool = False,
        passed: bool = False,
        depth_bp: int | None = None,
        dismissed: bool = False,
        generation: int | None = None,
        paper_generation: int | None = None,
    ) -> bool:
        """Store one act; answer whether it is on this reader's edition.

        Missing is 0; a stale write drops its act and still answers whether the item is.
        """
        await lock_reader_shared(self._session, user_id=self._user_id)
        presented = 0 if generation is None else generation
        paper_presented = 0 if paper_generation is None else paper_generation
        if presented != await self.generation():
            return await self._item_on_edition(edition_id, item_id)
        profile_id = await self._session.scalar(
            _EDITION_PAPER,
            {"edition_id": edition_id, "user_id": self._user_id},
        )
        if profile_id is None:
            return False
        if paper_presented != await self.generation(f"paper:{profile_id}"):
            return await self._item_on_edition(edition_id, item_id)
        result = await self._session.execute(
            _RECORD,
            {
                "user_id": self._user_id,
                "edition_id": edition_id,
                "item_id": item_id,
                "opened": opened,
                "seen": seen,
                "passed": passed,
                "depth_bp": depth_bp,
                "dismissed": dismissed,
            },
        )
        return bool(result.scalar_one())

    async def mark(
        self,
        edition_id: uuid.UUID,
        item_id: uuid.UUID,
        *,
        generation: int | None = None,
        paper_generation: int | None = None,
    ) -> bool:
        """True when the item is on the reader's edition (whether or not new).

        The shipped `POST …/reads` is one act — the open — of the same write path.
        """
        return await self.record(
            edition_id,
            item_id,
            opened=True,
            generation=generation,
            paper_generation=paper_generation,
        )
