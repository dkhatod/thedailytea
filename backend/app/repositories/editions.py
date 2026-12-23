"""Edition reads: the compose loads and the API list (docs/data-model.md invariants).

`EditionReadRepo` is the compose loads (whose `FOR UPDATE` and `DISTINCT ON`
read best as raw SQL) and the API list query; writes live in
`app.repositories.edition_writes`, re-exported here for existing imports.

Nothing here commits: the caller owns the transaction. Every read is scoped by
`user_id`; another user's row is simply not found (404, never 403).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.edition_pool import PoolCandidate as PoolCandidate
from app.repositories.edition_pool import PoolRead as PoolRead
from app.repositories.edition_sources import Source
from app.repositories.edition_writes import EditionWriteRepo
from app.repositories.pool_load import load_pool

__all__ = [
    "EditionReadRepo",
    "EditionWriteRepo",
    "PoolCandidate",
    "PoolRead",
    "Profile",
    "Source",
]


@dataclass(frozen=True)
class Profile:
    """The profile row as the composer needs it."""

    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    schedule: dict[str, object]


class EditionReadRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def next_edition_number(self, profile_id: uuid.UUID, *, user_id: uuid.UUID) -> int:
        """The next sequential edition number (rule E: never reused)."""
        number = await self._session.scalar(
            text(
                "SELECT COALESCE(MAX(number), 0) + 1 FROM editions"
                " WHERE paper_id = :p AND user_id = :u"
            ),
            {"p": profile_id, "u": user_id},
        )
        return int(number)

    async def load_sources(self, *, profile_id: uuid.UUID, user_id: uuid.UUID) -> list[Source]:
        rows = await self._session.execute(
            text(
                "SELECT ps.source_id, s.name, s.stated_name, ps.alias, ps.priority, s.tags,"
                " ps.section_key AS desk, ps.treatment, st.next_fetch_at"
                " FROM paper_sources ps JOIN sources s ON s.id = ps.source_id"
                " LEFT JOIN source_state st"
                "   ON st.source_id = ps.source_id AND st.user_id = ps.user_id"
                " WHERE ps.paper_id = :p AND ps.user_id = :u AND s.user_id = :u"
                "   AND s.enabled AND s.removed_at IS NULL AND NOT ps.muted"
                " ORDER BY ps.alias"
            ),
            {"p": profile_id, "u": user_id},
        )
        return [
            Source(
                source_id=r["source_id"],
                name=r["name"],
                stated_name=r["stated_name"],
                alias=r["alias"],
                priority=r["priority"],
                tags=tuple(r["tags"] or ()),
                desk=r["desk"],
                treatment=r["treatment"],
                next_fetch_at=r["next_fetch_at"],
            )
            for r in rows.mappings()
        ]

    async def load_pool(
        self,
        *,
        profile_id: uuid.UUID,
        user_id: uuid.UUID,
        source_ids: list[uuid.UUID],
        now: datetime,
    ) -> PoolRead:
        """The current candidate pool: the latest version of each item."""
        return await load_pool(
            self._session,
            profile_id=profile_id,
            user_id=user_id,
            source_ids=source_ids,
            now=now,
        )
