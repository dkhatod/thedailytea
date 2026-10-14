"""User-scoped paper (profile) queries (docs/schema.md §3.2).

Every statement filters by `user_id`; another user's paper is `NotFoundError`.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import RowMapping

from app.repositories.base import BaseRepository
from app.repositories.errors import NotFoundError


@dataclass(frozen=True)
class Profile:
    id: uuid.UUID
    name: str
    layout: dict[str, Any]
    schedule: dict[str, Any]


class ProfileRepository(BaseRepository):
    async def get(self, profile_id: uuid.UUID) -> Profile:
        row = await self._session.execute(
            text(
                "SELECT id, name, layout, schedule FROM profiles"
                " WHERE id = :id AND user_id = :user_id AND archived_at IS NULL"
            ),
            {"id": profile_id, "user_id": self.user_id},
        )
        record = row.mappings().first()
        if record is None:
            raise NotFoundError("paper")
        return _profile(record)

    async def first(self) -> Profile | None:
        """The user's oldest live paper, or None."""
        row = await self._session.execute(
            text(
                "SELECT id, name, layout, schedule FROM profiles"
                " WHERE user_id = :user_id AND archived_at IS NULL"
                " ORDER BY created_at, id LIMIT 1"
            ),
            {"user_id": self.user_id},
        )
        record = row.mappings().first()
        return _profile(record) if record is not None else None

    async def owner_timezone(self) -> str:
        """The owner's IANA timezone (`users.timezone`)."""
        row = await self._session.execute(
            text("SELECT timezone FROM users WHERE id = :user_id"), {"user_id": self.user_id}
        )
        timezone = row.scalar_one_or_none()
        if timezone is None:
            raise NotFoundError("user")
        return timezone

    async def create(
        self, *, name: str, layout: dict[str, Any], schedule: dict[str, Any]
    ) -> Profile:
        row = await self._session.execute(
            text(
                "INSERT INTO profiles (user_id, name, layout, schedule)"
                " VALUES (:user_id, :name, CAST(:layout AS jsonb), CAST(:schedule AS jsonb))"
                " RETURNING id, name, layout, schedule"
            ),
            {
                "user_id": self.user_id,
                "name": name,
                "layout": json.dumps(layout),
                "schedule": json.dumps(schedule),
            },
        )
        return _profile(row.mappings().one())


def _profile(record: RowMapping) -> Profile:
    return Profile(
        id=record["id"],
        name=record["name"],
        layout=record["layout"],
        schedule=record["schedule"],
    )
