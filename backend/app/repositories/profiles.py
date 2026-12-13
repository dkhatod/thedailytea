"""User-scoped paper (profile) queries (docs/schema.md §3.2).

Every statement filters by `user_id`; another user's paper is `NotFoundError`.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import datetime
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
    next_compose_at: datetime | None


class ProfileRepository(BaseRepository):
    async def get(self, profile_id: uuid.UUID) -> Profile:
        row = await self._session.execute(
            text(
                "SELECT id, name, layout, schedule, next_compose_at FROM profiles"
                " WHERE id = :id AND user_id = :user_id AND archived_at IS NULL"
            ),
            {"id": profile_id, "user_id": self.user_id},
        )
        record = row.mappings().first()
        if record is None:
            raise NotFoundError("paper")
        return _profile(record)

    async def list_live(self) -> list[Profile]:
        """Every live paper of this user, oldest first."""
        rows = await self._session.execute(
            text(
                "SELECT id, name, layout, schedule, next_compose_at FROM profiles"
                " WHERE user_id = :user_id AND archived_at IS NULL"
                " ORDER BY created_at, id"
            ),
            {"user_id": self.user_id},
        )
        return [_profile(record) for record in rows.mappings()]

    async def first(self) -> Profile | None:
        """The user's oldest live paper, or None."""
        row = await self._session.execute(
            text(
                "SELECT id, name, layout, schedule, next_compose_at FROM profiles"
                " WHERE user_id = :user_id AND archived_at IS NULL"
                " ORDER BY created_at, id LIMIT 1"
            ),
            {"user_id": self.user_id},
        )
        record = row.mappings().first()
        return _profile(record) if record is not None else None

    async def list_for_timezone_change(self) -> list[Profile]:
        rows = await self._session.execute(
            text(
                "SELECT id, name, layout, schedule, next_compose_at FROM profiles"
                " WHERE user_id = :user_id AND archived_at IS NULL FOR UPDATE"
            ),
            {"user_id": self.user_id},
        )
        return [_profile(row) for row in rows.mappings()]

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
        self,
        *,
        name: str,
        layout: dict[str, Any],
        schedule: dict[str, Any],
        next_compose_at: datetime | None,
    ) -> Profile:
        row = await self._session.execute(
            text(
                "INSERT INTO profiles (user_id, name, layout, schedule, next_compose_at, composer)"
                " VALUES (:user_id, :name, CAST(:layout AS jsonb), CAST(:schedule AS jsonb),"
                # ADR-0088 amendment 09 step 1: new papers default to curated.
                # The column server_default is still the historical 'legacy'
                # (migration 0025); step 1b flips it and existing rows.
                " :next_compose_at, 'curated')"
                " RETURNING id, name, layout, schedule, next_compose_at"
            ),
            {
                "user_id": self.user_id,
                "name": name,
                "layout": json.dumps(layout),
                "schedule": json.dumps(schedule),
                "next_compose_at": next_compose_at,
            },
        )
        return _profile(row.mappings().one())

    async def update_layout(self, profile_id: uuid.UUID, *, layout: dict[str, Any]) -> Profile:
        """Store an authored layout. The composer reads it for the next edition.

        The caller validates it first (`services.layouts.validate_layout`): a
        layout the composer cannot read must never reach this column.
        """
        row = await self._session.execute(
            text(
                "UPDATE profiles SET layout = CAST(:layout AS jsonb)"
                " WHERE id = :id AND user_id = :user_id AND archived_at IS NULL"
                " RETURNING id, name, layout, schedule, next_compose_at"
            ),
            {"id": profile_id, "user_id": self.user_id, "layout": json.dumps(layout)},
        )
        record = row.mappings().first()
        if record is None:
            raise NotFoundError("paper")
        return _profile(record)

    async def update_schedule(
        self, profile_id: uuid.UUID, *, schedule: dict[str, Any], next_compose_at: datetime | None
    ) -> Profile:
        """Store a schedule and its next slot together (the scheduler reads both)."""
        row = await self._session.execute(
            text(
                "UPDATE profiles SET schedule = CAST(:schedule AS jsonb),"
                " next_compose_at = :next_compose_at"
                " WHERE id = :id AND user_id = :user_id AND archived_at IS NULL"
                " RETURNING id, name, layout, schedule, next_compose_at"
            ),
            {
                "id": profile_id,
                "user_id": self.user_id,
                "schedule": json.dumps(schedule),
                "next_compose_at": next_compose_at,
            },
        )
        record = row.mappings().first()
        if record is None:
            raise NotFoundError("paper")
        return _profile(record)


def _profile(record: RowMapping) -> Profile:
    return Profile(
        id=record["id"],
        name=record["name"],
        layout=record["layout"],
        schedule=record["schedule"],
        next_compose_at=record["next_compose_at"],
    )
