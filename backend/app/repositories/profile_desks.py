"""A paper's per-section choices (ADR-0138). Every statement filters by `user_id`."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import text

from app.repositories.base import BaseRepository
from app.repositories.errors import NotFoundError


@dataclass(frozen=True)
class DeskChoice:
    desk_id: str
    room: str
    hidden: bool
    position: int | None


# `list` is also a method name below, so method annotations read the builtin
# `list` through this module-scope alias, not the shadowing method.
DeskChoices = list[DeskChoice]


class ProfileDeskRepository(BaseRepository):
    async def list(self, profile_id: uuid.UUID) -> DeskChoices:
        rows = await self._session.execute(
            text(
                "SELECT section_key AS desk_id, room, hidden, position FROM paper_sections"
                " WHERE paper_id = :p AND user_id = :u AND custom = false"
                " ORDER BY position NULLS LAST, section_key"
            ),
            {"p": profile_id, "u": self.user_id},
        )
        return [
            DeskChoice(
                desk_id=row["desk_id"],
                room=row["room"],
                hidden=row["hidden"],
                position=row["position"],
            )
            for row in rows.mappings()
        ]

    async def replace(self, profile_id: uuid.UUID, choices: DeskChoices) -> None:
        """Make these the paper's only choices: one write, so the set is never half-saved."""
        owned = await self._session.execute(
            text("SELECT* FROM papers WHERE id=:p AND user_id=:u AND archived_at ISNULL FOR SHARE"),
            {"p": profile_id, "u": self.user_id},
        )
        if owned.first() is None:
            raise NotFoundError("paper")
        keys = [choice.desk_id for choice in choices]
        await self._session.execute(
            text(
                "DELETE FROM paper_sections WHERE paper_id = :p AND user_id = :u"
                " AND custom = false AND NOT (section_key = ANY(:keys))"
            ),
            {"p": profile_id, "u": self.user_id, "keys": keys},
        )
        for choice in choices:
            await self._session.execute(
                text(
                    "INSERT INTO paper_sections"
                    " (paper_id, user_id, section_key, room, hidden, position)"
                    " VALUES (:p, :u, :d, :r, :h, :pos)"
                    " ON CONFLICT (paper_id, section_key) DO UPDATE"
                    " SET room = EXCLUDED.room, hidden = EXCLUDED.hidden,"
                    " position = EXCLUDED.position"
                    " WHERE paper_sections.custom = false"
                ),
                {
                    "p": profile_id,
                    "u": self.user_id,
                    "d": choice.desk_id,
                    "r": choice.room,
                    "h": choice.hidden,
                    "pos": choice.position,
                },
            )
