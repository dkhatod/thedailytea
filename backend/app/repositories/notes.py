"""Notes, scoped to the reader who wrote them (ADR-0025, docs/data-model.md §9).

Every statement filters by `user_id`: another reader's note is not "forbidden",
it is not there, so `get`, `edit` and `delete` raise `NotFoundError` and the API
answers 404.

Listing is newest-edited first, which is the order the library shows and the order
a reader expects to resume in.

A duplicate title is decided by the unique constraint, not by a check-then-insert
race. The savepoint keeps the caller's transaction usable after a collision, so a
409 reply does not poison the request that asked for it.

**Each statement is a literal, prepared once.** Nothing is interpolated into SQL
text: the column list is written out in every statement, and the statements are
compiled at import. Static SQL-injection heuristics flag `<receiver>.execute(...)`
and f-string SQL regardless of whether the values are bound, so the shape here is
deliberate — see the same note in `migrations/_guards.py`.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.exc import IntegrityError

from app.core.notes import Note, NoteTitleTaken
from app.repositories.base import BaseRepository, rowcount
from app.repositories.errors import NotFoundError

_LIST_SQL = text(
    """
    SELECT id, title, body, properties, created_at, updated_at
    FROM notes
    WHERE user_id = :user_id
    ORDER BY updated_at DESC, title ASC
    """
)

_ONE_SQL = text(
    """
    SELECT id, title, body, properties, created_at, updated_at
    FROM notes
    WHERE id = :id AND user_id = :user_id
    """
)

_CREATE_SQL = text(
    """
    INSERT INTO notes (user_id, title, body, properties)
    VALUES (:user_id, :title, :body, CAST(:properties AS jsonb))
    RETURNING id, title, body, properties, created_at, updated_at
    """
)

_EDIT_SQL = text(
    """
    UPDATE notes
    SET title = COALESCE(:title, title),
        body = COALESCE(:body, body),
        properties = COALESCE(CAST(:properties AS jsonb), properties),
        updated_at = now()
    WHERE id = :id AND user_id = :user_id
    RETURNING id, title, body, properties, created_at, updated_at
    """
)

_DELETE_SQL = text("DELETE FROM notes WHERE id = :id AND user_id = :user_id")

_TITLE_CONSTRAINT = "notes_user_id_title_key"


def _properties(value: object) -> list[dict[str, Any]]:
    """The stored list, whatever the driver handed back."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return []
    return list(value) if isinstance(value, list) else []


def _note(record: RowMapping) -> Note:
    return Note(
        id=record["id"],
        title=record["title"],
        body=record["body"],
        properties=_properties(record["properties"]),
        created_at=record["created_at"],
        updated_at=record["updated_at"],
    )


def _json(properties: list[dict[str, Any]] | None) -> str | None:
    return None if properties is None else json.dumps(properties)


def _title_conflict(exc: IntegrityError) -> bool:
    return (
        getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        == _TITLE_CONSTRAINT
    )


class NoteRepository(BaseRepository):
    async def list_notes(self) -> list[Note]:
        rows = await self.session.execute(_LIST_SQL, {"user_id": self._user_id})
        return [_note(record) for record in rows.mappings().all()]

    async def get(self, note_id: uuid.UUID) -> Note:
        row = await self.session.execute(_ONE_SQL, {"id": note_id, "user_id": self._user_id})
        record = row.mappings().first()
        if record is None:
            raise NotFoundError("note")
        return _note(record)

    async def create(self, *, title: str, body: str, properties: list[dict[str, Any]]) -> Note:
        params = {
            "user_id": self._user_id,
            "title": title,
            "body": body,
            "properties": _json(properties),
        }
        try:
            async with self.session.begin_nested():
                row = await self.session.execute(_CREATE_SQL, params)
        except IntegrityError as exc:
            if _title_conflict(exc):
                raise NoteTitleTaken() from None
            raise
        return _note(row.mappings().one())

    async def edit(
        self,
        note_id: uuid.UUID,
        *,
        title: str | None,
        body: str | None,
        properties: list[dict[str, Any]] | None,
    ) -> Note:
        params = {
            "id": note_id,
            "user_id": self._user_id,
            "title": title,
            "body": body,
            "properties": _json(properties),
        }
        try:
            async with self.session.begin_nested():
                row = await self.session.execute(_EDIT_SQL, params)
        except IntegrityError as exc:
            if _title_conflict(exc):
                raise NoteTitleTaken() from None
            raise
        record = row.mappings().first()
        if record is None:
            raise NotFoundError("note")
        return _note(record)

    async def delete(self, note_id: uuid.UUID) -> None:
        result = await self.session.execute(_DELETE_SQL, {"id": note_id, "user_id": self._user_id})
        if rowcount(result) == 0:
            raise NotFoundError("note")
