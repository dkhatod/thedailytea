"""A paper's per-section choices (ADR-0138). Every statement filters by `user_id`."""

from __future__ import annotations

import uuid

from sqlalchemy import text

from app.repositories.base import BaseRepository
from app.repositories.errors import NotFoundError
from app.repositories.paper_section_choices import DeskChoice as DeskChoice
from app.repositories.paper_section_choices import DeskChoices as DeskChoices


class ProfileDeskRepository(BaseRepository):
    async def list(self, profile_id: uuid.UUID) -> DeskChoices:
        rows = await self._session.execute(
            text(
                "SELECT section_key AS desk_id, room, hidden, position, name,"
                " parent_section_key AS parent_desk_id, cloth FROM paper_sections"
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
                name=row["name"],
                parent_desk_id=row["parent_desk_id"],
                cloth=row["cloth"],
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
        collisions = await self._session.execute(
            text(
                "SELECT section_key FROM paper_sections"
                " WHERE paper_id = :p AND user_id = :u AND custom = true"
                " AND section_key = ANY(:keys)"
            ),
            {"p": profile_id, "u": self.user_id, "keys": keys},
        )
        collided = collisions.scalars().first()
        if collided is not None:
            raise ValueError(
                f"desk choice {collided!r} names a custom section on this paper;"
                " Fix: choose another desk id or remove the custom section"
            )
        await self._session.execute(
            text(
                "DELETE FROM paper_sections WHERE paper_id = :p AND user_id = :u"
                " AND custom = false AND NOT (section_key = ANY(:keys))"
            ),
            {"p": profile_id, "u": self.user_id, "keys": keys},
        )
        for choice in choices:
            saved = await self._session.execute(
                text(
                    "INSERT INTO paper_sections"
                    " (paper_id, user_id, section_key, room, hidden, position, name,"
                    " parent_section_key, cloth)"
                    " VALUES (:p, :u, :d, :r, :h, :pos, :name, :parent, :cloth)"
                    " ON CONFLICT (paper_id, section_key) DO UPDATE"
                    " SET room = EXCLUDED.room, hidden = EXCLUDED.hidden,"
                    " position = EXCLUDED.position, name = EXCLUDED.name,"
                    " parent_section_key = EXCLUDED.parent_section_key, cloth = EXCLUDED.cloth"
                    " WHERE paper_sections.custom = false"
                    " RETURNING section_key"
                ),
                {
                    "p": profile_id,
                    "u": self.user_id,
                    "d": choice.desk_id,
                    "r": choice.room,
                    "h": choice.hidden,
                    "pos": choice.position,
                    "name": choice.name,
                    "parent": choice.parent_desk_id,
                    "cloth": choice.cloth,
                },
            )
            if saved.first() is None:
                raise ValueError(
                    f"desk choice {choice.desk_id!r} was not saved; Fix: choose another desk id"
                )
