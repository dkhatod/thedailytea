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
from sqlalchemy.sql.elements import TextClause

from app.core.notes import KeptMark, KeptSource, Note, NoteTitleTaken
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
        properties = COALESCE(CAST(:properties AS jsonb), properties)
    WHERE id = :id AND user_id = :user_id
    RETURNING id, title, body, properties, created_at, updated_at
    """
)

_DELETE_SQL = text("DELETE FROM notes WHERE id = :id AND user_id = :user_id")

_MARKS_SQL = text(
    """
    SELECT m.highlight_id,
           h.item_version_id,
           h.block_index,
           h.quote,
           h.colour,
           COALESCE(h.origin_title, v.title) AS item_title,
           COALESCE(h.origin_url, v.url) AS item_url,
           h.origin_source_name AS source_name
    FROM note_marks m
    JOIN item_highlights h ON h.id = m.highlight_id AND h.user_id = m.user_id
    JOIN item_versions v ON v.id = h.item_version_id AND v.user_id = m.user_id
    WHERE m.note_id = :note_id AND m.user_id = :user_id
    ORDER BY m.position, m.created_at
    """
)

# `ON CONFLICT DO NOTHING` because keeping the same mark again is the reader
# pressing the same button twice, not a second pin. Position is max+1 for the
# same reason a list appends: two concurrent keeps can compute the same number,
# and then `created_at` decides — order is a display detail, not an invariant.
_KEEP_MARK_SQL = text(
    """
    INSERT INTO note_marks (note_id, user_id, highlight_id, position)
    VALUES (
        :note_id,
        :user_id,
        :highlight_id,
        COALESCE(
            (SELECT max(position) + 1 FROM note_marks
             WHERE note_id = :note_id AND user_id = :user_id),
            0
        )
    )
    ON CONFLICT (note_id, highlight_id) DO NOTHING
    """
)

_UNKEEP_MARK_SQL = text(
    """
    DELETE FROM note_marks
    WHERE note_id = :note_id AND user_id = :user_id AND highlight_id = :highlight_id
    """
)

_ASIDE_SQL = text(
    """
    SELECT highlight_id
    FROM note_aside_marks
    WHERE note_id = :note_id AND user_id = :user_id
    ORDER BY created_at, highlight_id
    """
)

# `ON CONFLICT DO NOTHING` for the same reason `_KEEP_MARK_SQL` has it: setting the
# same comment aside twice is one judgment, not two.
_SET_ASIDE_SQL = text(
    """
    INSERT INTO note_aside_marks (note_id, user_id, highlight_id)
    VALUES (:note_id, :user_id, :highlight_id)
    ON CONFLICT (note_id, highlight_id) DO NOTHING
    """
)

_CLEAR_ASIDE_SQL = text(
    """
    DELETE FROM note_aside_marks
    WHERE note_id = :note_id AND user_id = :user_id AND highlight_id = :highlight_id
    """
)

_SOURCES_SQL = text(
    """
    SELECT s.item_id, exact.title AS item_title, exact.url AS item_url
    FROM note_sources s
    JOIN items i ON i.id = s.item_id AND i.user_id = s.user_id
    JOIN item_versions exact
      ON exact.id = s.item_version_id AND exact.user_id = s.user_id
    WHERE s.note_id = :note_id AND s.user_id = :user_id
    ORDER BY s.position, s.created_at
    """
)

_KEEP_SOURCE_SQL = text(
    """
    INSERT INTO note_sources (note_id, user_id, item_id, item_version_id, position)
    VALUES (
        :note_id,
        :user_id,
        :item_id,
        (SELECT id FROM item_versions
         WHERE item_id = :item_id AND user_id = :user_id
         ORDER BY revision DESC LIMIT 1),
        COALESCE(
            (SELECT max(position) + 1 FROM note_sources
             WHERE note_id = :note_id AND user_id = :user_id),
            0
        )
    )
    ON CONFLICT (note_id, item_id) DO NOTHING
    """
)

_UNKEEP_SOURCE_SQL = text(
    """
    DELETE FROM note_sources
    WHERE note_id = :note_id AND user_id = :user_id AND item_id = :item_id
    """
)

_TITLE_CONSTRAINT = "notes_user_id_title_key"

#: Which row was missing when a kept row's foreign key is violated. Both keys are
#: composite and carry `user_id`, so a note or a mark that belongs to another
#: reader cannot be referenced at all — the database refuses it, and the answer is
#: the same 404 as a row that does not exist.
_KEPT_MISSING = {
    "note_marks_note_id_user_fkey": "note",
    "note_marks_highlight_id_user_fkey": "highlight",
    "note_sources_note_id_user_fkey": "note",
    "note_sources_item_id_user_fkey": "item",
    "note_sources_item_version_id_user_fkey": "item",
    "note_sources_item_version_id_not_null": "item",
    "note_aside_marks_note_id_user_fkey": "note",
    "note_aside_marks_highlight_id_user_fkey": "highlight",
}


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


def _kept_mark(record: RowMapping) -> KeptMark:
    return KeptMark(
        highlight_id=record["highlight_id"],
        item_version_id=record["item_version_id"],
        block_index=int(record["block_index"]),
        quote=record["quote"],
        colour=record["colour"],
        item_title=record["item_title"],
        item_url=record["item_url"],
        source_name=record["source_name"],
    )


def _kept_source(record: RowMapping) -> KeptSource:
    return KeptSource(
        item_id=record["item_id"],
        item_title=record["item_title"],
        item_url=record["item_url"],
    )


def _json(properties: list[dict[str, Any]] | None) -> str | None:
    return None if properties is None else json.dumps(properties)


def _constraint(exc: IntegrityError) -> str | None:
    return getattr(getattr(exc.orig, "diag", None), "constraint_name", None)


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
            if _constraint(exc) == _TITLE_CONSTRAINT:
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
            if _constraint(exc) == _TITLE_CONSTRAINT:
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

    # --- the material a note keeps ------------------------------------------
    #
    # Reading these two verifies the note first, so another reader's note is a 404
    # rather than an empty list. That costs a query per list: an empty answer must
    # never be ambiguous between "nothing kept" and "not yours".

    async def kept_marks(self, note_id: uuid.UUID) -> list[KeptMark]:
        await self.get(note_id)
        rows = await self.session.execute(
            _MARKS_SQL, {"note_id": note_id, "user_id": self._user_id}
        )
        return [_kept_mark(record) for record in rows.mappings().all()]

    async def kept_sources(self, note_id: uuid.UUID) -> list[KeptSource]:
        await self.get(note_id)
        rows = await self.session.execute(
            _SOURCES_SQL, {"note_id": note_id, "user_id": self._user_id}
        )
        return [_kept_source(record) for record in rows.mappings().all()]

    async def aside_marks(self, note_id: uuid.UUID) -> list[uuid.UUID]:
        await self.get(note_id)
        rows = await self.session.execute(
            _ASIDE_SQL, {"note_id": note_id, "user_id": self._user_id}
        )
        return [record["highlight_id"] for record in rows.mappings().all()]

    async def set_aside(self, note_id: uuid.UUID, highlight_id: uuid.UUID) -> None:
        """Sink a comment out of this note's list. Idempotent, as `keep_mark` is."""
        await self._keep(
            _SET_ASIDE_SQL,
            {"note_id": note_id, "user_id": self._user_id, "highlight_id": highlight_id},
        )

    async def clear_aside(self, note_id: uuid.UUID, highlight_id: uuid.UUID) -> None:
        result = await self.session.execute(
            _CLEAR_ASIDE_SQL,
            {"note_id": note_id, "user_id": self._user_id, "highlight_id": highlight_id},
        )
        if rowcount(result) == 0:
            raise NotFoundError("mark")

    async def keep_mark(self, note_id: uuid.UUID, highlight_id: uuid.UUID) -> None:
        """Pin a mark to a note. Idempotent: keeping it again changes nothing."""
        await self._keep(
            _KEEP_MARK_SQL,
            {"note_id": note_id, "user_id": self._user_id, "highlight_id": highlight_id},
        )

    async def unkeep_mark(self, note_id: uuid.UUID, highlight_id: uuid.UUID) -> None:
        result = await self.session.execute(
            _UNKEEP_MARK_SQL,
            {"note_id": note_id, "user_id": self._user_id, "highlight_id": highlight_id},
        )
        if rowcount(result) == 0:
            raise NotFoundError("mark")

    async def keep_source(self, note_id: uuid.UUID, item_id: uuid.UUID) -> None:
        """Keep an article's reading with the note. Idempotent, as `keep_mark` is."""
        await self._keep(
            _KEEP_SOURCE_SQL,
            {"note_id": note_id, "user_id": self._user_id, "item_id": item_id},
        )

    async def unkeep_source(self, note_id: uuid.UUID, item_id: uuid.UUID) -> None:
        result = await self.session.execute(
            _UNKEEP_SOURCE_SQL,
            {"note_id": note_id, "user_id": self._user_id, "item_id": item_id},
        )
        if rowcount(result) == 0:
            raise NotFoundError("item")

    async def _keep(self, statement: TextClause, params: dict[str, object]) -> None:
        """Insert one kept row, or 404 when a key names something not this reader's."""
        try:
            async with self.session.begin_nested():
                await self.session.execute(statement, params)
        except IntegrityError as exc:
            if (
                getattr(getattr(exc.orig, "diag", None), "table_name", None) == "note_sources"
                and getattr(getattr(exc.orig, "diag", None), "column_name", None)
                == "item_version_id"
            ):
                raise NotFoundError("item") from None
            missing = _KEPT_MISSING.get(_constraint(exc) or "")
            if missing is not None:
                raise NotFoundError(missing) from None
            raise
