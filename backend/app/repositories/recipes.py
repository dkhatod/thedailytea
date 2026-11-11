"""User-scoped saved recipes (ADR-0069).

A recipe is source configuration, not content. Every read and write takes the
repository's `user_id`, so another user's recipe is a 404, not a 403.
"""
from __future__ import annotations

import datetime as dt
import json
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import RowMapping

from app.repositories.base import BaseRepository, rowcount
from app.repositories.errors import NotFoundError


@dataclass(frozen=True)
class RecipeRow:
    id: uuid.UUID
    name: str
    recipe: dict[str, Any]
    created_at: dt.datetime
    updated_at: dt.datetime


_SELECT = (
    "SELECT id, name, recipe, created_at, updated_at FROM recipes"
    " WHERE user_id = :user_id"
)


def _row(record: RowMapping) -> RecipeRow:
    recipe = record["recipe"]
    return RecipeRow(
        id=record["id"],
        name=record["name"],
        recipe=dict(recipe) if isinstance(recipe, dict) else {},
        created_at=record["created_at"],
        updated_at=record["updated_at"],
    )


class RecipeRepository(BaseRepository):
    async def list(self) -> list[RecipeRow]:
        rows = await self._session.execute(
            text(f"{_SELECT} ORDER BY created_at, id"), {"user_id": self.user_id}
        )
        return [_row(record) for record in rows.mappings()]

    async def get(self, recipe_id: uuid.UUID) -> RecipeRow:
        row = await self._session.execute(
            text(f"{_SELECT} AND id = :id"), {"user_id": self.user_id, "id": recipe_id}
        )
        record = row.mappings().first()
        if record is None:
            raise NotFoundError("recipe")
        return _row(record)

    async def create(self, *, name: str, recipe: dict[str, Any]) -> RecipeRow | None:
        """Insert a recipe, or return None when this user already has that name."""
        row = await self._session.execute(
            text(
                "INSERT INTO recipes (user_id, name, recipe)"
                " VALUES (:user_id, :name, CAST(:recipe AS jsonb))"
                " ON CONFLICT (user_id, name) DO NOTHING"
                " RETURNING id, name, recipe, created_at, updated_at"
            ),
            {"user_id": self.user_id, "name": name, "recipe": json.dumps(recipe)},
        )
        record = row.mappings().first()
        return _row(record) if record is not None else None

    async def name_taken(self, name: str, *, exclude_id: uuid.UUID | None = None) -> bool:
        """Whether this user already has `name`, ignoring one row when editing."""
        row = await self._session.execute(
            text(
                "SELECT 1 FROM recipes WHERE user_id = :user_id AND name = :name"
                " AND (:exclude_id IS NULL OR id <> :exclude_id) LIMIT 1"
            ),
            {"user_id": self.user_id, "name": name, "exclude_id": exclude_id},
        )
        return row.first() is not None

    async def update(
        self, recipe_id: uuid.UUID, *, name: str, recipe: dict[str, Any]
    ) -> RecipeRow:
        row = await self._session.execute(
            text(
                "UPDATE recipes SET name = :name, recipe = CAST(:recipe AS jsonb),"
                " updated_at = now()"
                " WHERE id = :id AND user_id = :user_id"
                " RETURNING id, name, recipe, created_at, updated_at"
            ),
            {
                "id": recipe_id,
                "user_id": self.user_id,
                "name": name,
                "recipe": json.dumps(recipe),
            },
        )
        record = row.mappings().first()
        if record is None:
            raise NotFoundError("recipe")
        return _row(record)

    async def delete(self, recipe_id: uuid.UUID) -> None:
        result = await self._session.execute(
            text("DELETE FROM recipes WHERE id = :id AND user_id = :user_id"),
            {"id": recipe_id, "user_id": self.user_id},
        )
        if rowcount(result) == 0:
            raise NotFoundError("recipe")
