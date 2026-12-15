"""The Memory row's two counts and one delete, by paper (ADR-0096 §4).

Nothing here reads an item's text. Every statement takes the reader's user id,
and Forget can only reach opens on editions this reader owns in this paper. A
dismissal is the reader's own act, so it survives Forget (ADR-0096 amendment 1).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.base import BaseRepository, rowcount

#: The Memory row counts the paper's recent editions, not its whole history.
RECENT_EDITIONS = 14

_REPORT = text(
    """
    WITH recent AS (
        SELECT id FROM editions
        WHERE user_id = :user_id AND profile_id = :profile_id
        ORDER BY composed_at DESC
        LIMIT :recent
    )
    SELECT
        (SELECT count(*) FROM edition_items ei
          JOIN recent r ON r.id = ei.edition_id
          WHERE ei.user_id = :user_id) AS placed,
        (SELECT count(*) FROM item_reads ir
          JOIN recent r ON r.id = ir.edition_id
          WHERE ir.user_id = :user_id AND ir.read_at IS NOT NULL) AS opened,
        (SELECT count(*) FROM recent) AS editions
    """
)

#: Delete read-only rows first, then clear reading on rows with another act, so
#: `item_reads_act_check` never sees a row with no fact (ADR-0096 amendment 1).
#: The statements are literals with bound parameters, never built from input.
_FORGET_EMPTY = text(
    "DELETE FROM item_reads"
    " WHERE user_id = :user_id AND edition_id IN ("
    "   SELECT id FROM editions WHERE user_id = :user_id AND profile_id = :profile_id)"
    "   AND seen_at IS NULL AND dismissed_at IS NULL"
)

_FORGET_READING = text(
    "UPDATE item_reads SET read_at = NULL, passed_at = NULL, depth_bp = 0"
    " WHERE user_id = :user_id AND edition_id IN ("
    "   SELECT id FROM editions WHERE user_id = :user_id AND profile_id = :profile_id)"
)


@dataclass(frozen=True)
class MemoryReport:
    placed: int
    opened: int
    editions: int


class PaperMemoryRepository(BaseRepository):
    def __init__(self, session: AsyncSession, *, user_id: uuid.UUID) -> None:
        super().__init__(session, user_id=user_id)

    async def report(self, *, profile_id: uuid.UUID) -> MemoryReport:
        result = await self.session.execute(
            _REPORT,
            {
                "user_id": self.user_id,
                "profile_id": profile_id,
                "recent": RECENT_EDITIONS,
            },
        )
        row = result.mappings().one()
        return MemoryReport(placed=row["placed"], opened=row["opened"], editions=row["editions"])

    async def forget(self, *, profile_id: uuid.UUID) -> int:
        """Clear this reader's opens in this paper; keep dismissals and print history.

        Bumps this paper's clearing generation in the same transaction
        (slice D): in-flight writes issued before this forget for this
        paper cannot recreate what was just cleared, and other papers'
        in-flight acts are untouched (their scopes did not move).
        """
        params = {"user_id": self.user_id, "profile_id": profile_id}
        emptied = rowcount(await self.session.execute(_FORGET_EMPTY, params))
        cleared = rowcount(await self.session.execute(_FORGET_READING, params))
        await self.session.execute(
            text(
                "INSERT INTO read_clearings (user_id, scope_key, generation, cleared_at)"
                " VALUES (:user_id, 'paper:' || CAST(:profile_id AS text), 1, now())"
                " ON CONFLICT (user_id, scope_key) DO UPDATE SET"
                " generation = read_clearings.generation + 1, cleared_at = now()"
            ),
            {"user_id": self.user_id, "profile_id": profile_id},
        )
        return emptied + cleared
