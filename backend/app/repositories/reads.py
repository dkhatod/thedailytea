"""Read state, scoped to the reader (ADR-0014, ADR-0096 amendment 1 §2-§4).

One row per (reader, edition, item) holds every act the reader did with one printed piece: the
open, the deepest point reached, a page seen unopened, a quick leave and a dismissal. Every act is
one monotonic merge into that row — first-write for the instants (`COALESCE`) and a maximum for
depth (`GREATEST`) — so a duplicate, a retry or an out-of-order write can never corrupt the
memory, and the server keeps no counter.

Marking uses `INSERT … SELECT` over `edition_items`, in the same statement that reports whether the
item is on the reader's edition: the check and the write are one statement, so there is no gap for
a race to sit in, and another reader's edition inserts nothing and answers 404.

What the state says back, and the clears that fence an in-flight act out, are
`app.repositories.read_state`, which this class inherits.
"""

from __future__ import annotations

import uuid

from sqlalchemy import text

from app.repositories.read_state import ReadStateRepository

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


class ReadRepository(ReadStateRepository):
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
        """Store one act on one printed piece; answer whether the item is on this reader's edition.

        One statement does all of it, so there is no read-then-write gap. `False` means the item
        is not on the reader's edition, which is the route's 404. A depth-only write for an item
        that *is* on the edition is dropped and still answers `True`: the request was valid, the
        act had nothing to extend yet.

        A write presenting a stale `generation` (issued before a forget
        bumped the counter) is dropped here and still answers whether the
        item is on the edition: cleared evidence is never recreated by an
        in-flight write, and the 404 rule for foreign editions is unchanged.
        Writes presenting no generation are outside the fence, as before.
        """
        if generation is not None or paper_generation is not None:
            stale = generation is not None and generation != await self.generation()
            if not stale and paper_generation is not None:
                profile_id = await self._session.scalar(
                    text(
                        "SELECT profile_id FROM editions"
                        " WHERE id = :edition_id AND user_id = :user_id"
                    ),
                    {"edition_id": edition_id, "user_id": self._user_id},
                )
                if profile_id is None:
                    return False
                stale = paper_generation != await self.generation(f"paper:{profile_id}")
            if stale:
                return await self.edition_exists(edition_id)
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
