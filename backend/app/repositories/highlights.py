"""Marks in the margin, scoped to the reader who made them (ADR-0014).

Every statement filters by `user_id`. Another reader's mark is not "forbidden":
it is not there, so `edit` and `delete` raise `HighlightNotFound` and the route
answers 404. Listing is by item version, because that is what a page draws.

`create` is idempotent on the range: marking the same words twice returns the
mark that already exists rather than a second copy, which is what a reader
selection that fires twice should do. A second *comment* on that range is not a
second selection, though, so it joins the first (separated by a blank line)
instead of being dropped.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import RowMapping

from app.core.highlights import Highlight, HighlightNotFound
from app.repositories.base import BaseRepository, rowcount
from app.repositories.item_versions import ItemVersionRead

_LIST_SQL = """
    SELECT id, item_version_id, block_index, start_offset, end_offset, quote,
           colour, note, created_at
    FROM item_highlights
    WHERE user_id = :user_id AND item_version_id = :item_version_id
    ORDER BY block_index, start_offset
"""

_CREATE_SQL = """
    INSERT INTO item_highlights
        (user_id, item_version_id, block_index, start_offset, end_offset, quote, colour, note)
    VALUES
        (:user_id, :item_version_id, :block_index, :start_offset, :end_offset, :quote,
         :colour, :note)
    ON CONFLICT (user_id, item_version_id, block_index, start_offset, end_offset)
    DO NOTHING
    RETURNING id, item_version_id, block_index, start_offset, end_offset, quote,
              colour, note, created_at
"""

_ONE_SQL = """
    SELECT id, item_version_id, block_index, start_offset, end_offset, quote,
           colour, note, created_at
    FROM item_highlights
    WHERE user_id = :user_id AND item_version_id = :item_version_id
      AND block_index = :block_index AND start_offset = :start_offset
      AND end_offset = :end_offset
"""

_EDIT_SQL = """
    UPDATE item_highlights
    SET colour = COALESCE(:colour, colour),
        note = COALESCE(:note, note),
        updated_at = now()
    WHERE id = :id AND user_id = :user_id
    RETURNING id, item_version_id, block_index, start_offset, end_offset, quote,
              colour, note, created_at
"""

_DELETE_SQL = "DELETE FROM item_highlights WHERE id = :id AND user_id = :user_id"


def _join_comment(existing: str | None, incoming: str | None) -> str | None:
    """The note to store, or None when nothing has to be written."""
    text = (incoming or "").strip()
    if not text:
        return None
    if existing is None or not existing.strip():
        return text
    if text in existing:
        return None
    return f"{existing}\n\n{text}"


_LIST = text(_LIST_SQL)
_CREATE = text(_CREATE_SQL)
_ONE = text(_ONE_SQL)
_EDIT = text(_EDIT_SQL)
_DELETE = text(_DELETE_SQL)


def _highlight(record: RowMapping) -> Highlight:
    return Highlight(
        id=record["id"],
        item_version_id=record["item_version_id"],
        block_index=int(record["block_index"]),
        start_offset=int(record["start_offset"]),
        end_offset=int(record["end_offset"]),
        quote=record["quote"],
        colour=record["colour"],
        note=record["note"],
        created_at=record["created_at"],
    )


class HighlightRepository(BaseRepository):
    async def list_for_version(self, item_version_id: uuid.UUID) -> list[Highlight]:
        await ItemVersionRead(self._session, user_id=self.user_id).require_owned(item_version_id)
        rows = await self._session.execute(
            _LIST,
            {"user_id": self._user_id, "item_version_id": item_version_id},
        )
        return [_highlight(record) for record in rows.mappings().all()]

    async def create(
        self,
        *,
        item_version_id: uuid.UUID,
        block_index: int,
        start_offset: int,
        end_offset: int,
        quote: str,
        colour: str,
        note: str | None,
    ) -> tuple[Highlight, bool]:
        """The mark, and whether this call made it."""
        await ItemVersionRead(self._session, user_id=self.user_id).require_owned(item_version_id)
        params: dict[str, Any] = {
            "user_id": self._user_id,
            "item_version_id": item_version_id,
            "block_index": block_index,
            "start_offset": start_offset,
            "end_offset": end_offset,
            "quote": quote,
            "colour": colour,
            "note": note,
        }
        created = await self._session.execute(_CREATE, params)
        record = created.mappings().first()
        if record is not None:
            return _highlight(record), True
        existing = await self._session.execute(_ONE, params)
        found = existing.mappings().first()
        if found is None:
            raise HighlightNotFound()
        current = _highlight(found)
        joined = _join_comment(current.note, note)
        if joined is not None:
            return await self.edit(current.id, colour=None, note=joined), False
        return current, False

    async def edit(
        self,
        highlight_id: uuid.UUID,
        *,
        colour: str | None,
        note: str | None,
    ) -> Highlight:
        row = await self._session.execute(
            _EDIT,
            {"id": highlight_id, "user_id": self._user_id, "colour": colour, "note": note},
        )
        record = row.mappings().first()
        if record is None:
            raise HighlightNotFound()
        return _highlight(record)

    async def delete(self, highlight_id: uuid.UUID) -> None:
        result = await self._session.execute(
            _DELETE, {"id": highlight_id, "user_id": self._user_id}
        )
        if rowcount(result) == 0:
            raise HighlightNotFound()
