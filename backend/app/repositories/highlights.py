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

from app.core.highlights import (
    Highlight,
    HighlightNotFound,
    HighlightOriginError,
    HighlightRangeError,
    block_text,
)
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
        (user_id, item_version_id, block_index, start_offset, end_offset, quote, colour, note,
         origin_edition_id, origin_title, origin_url, origin_source_name)
    VALUES
        (:user_id, :item_version_id, :block_index, :start_offset, :end_offset, :quote,
         :colour, :note, :origin_edition_id, :origin_title, :origin_url,
         :origin_source_name)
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
        edition_id: uuid.UUID | None = None,
    ) -> tuple[Highlight, bool]:
        """The mark, and whether this call made it.

        Capture verifies what it promises (slice E): the range must name
        text this version actually has (E3), a claimed origin edition must
        actually have printed this version (E2), and title/url/source-name
        are snapshotted now so the kept excerpt outlives the version row.
        """
        version = await ItemVersionRead(self._session, user_id=self.user_id).get(item_version_id)
        self._verify_range(version.payload, block_index, start_offset, end_offset, quote)
        origin_edition_id: uuid.UUID | None = None
        if edition_id is not None:
            included = await self._session.scalar(
                text(
                    "SELECT 1 FROM edition_items ei"
                    " JOIN editions e ON e.id = ei.edition_id AND e.user_id = ei.user_id"
                    " WHERE ei.user_id = :user_id AND ei.edition_id = :edition_id"
                    " AND ei.item_version_id = :item_version_id"
                ),
                {
                    "user_id": self._user_id,
                    "edition_id": edition_id,
                    "item_version_id": item_version_id,
                },
            )
            if included is None:
                raise HighlightOriginError()
            origin_edition_id = edition_id
        snapshot = await self._session.execute(
            text(
                "SELECT v.title, v.url, s.name AS source_name"
                " FROM item_versions v"
                " JOIN items i ON i.id = v.item_id AND i.user_id = v.user_id"
                " LEFT JOIN sources s ON s.id = i.source_id AND s.user_id = v.user_id"
                " WHERE v.id = :item_version_id AND v.user_id = :user_id"
            ),
            {"item_version_id": item_version_id, "user_id": self._user_id},
        )
        snap = snapshot.mappings().first()
        params: dict[str, Any] = {
            "user_id": self._user_id,
            "item_version_id": item_version_id,
            "block_index": block_index,
            "start_offset": start_offset,
            "end_offset": end_offset,
            "quote": quote,
            "colour": colour,
            "note": note,
            "origin_edition_id": origin_edition_id,
            "origin_title": snap["title"] if snap else None,
            "origin_url": snap["url"] if snap else None,
            "origin_source_name": snap["source_name"] if snap else None,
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

    @staticmethod
    def _verify_range(
        payload: Any, block_index: int, start_offset: int, end_offset: int, quote: str
    ) -> None:
        """Refuse a mark whose range/quote the version's own text contradicts.

        Only blocks with extractable text are verified (see
        `core.highlights.block_text`); a body-less payload or a textless
        block keeps the client's quote, as before.
        """
        body = payload.get("body") if isinstance(payload, dict) else None
        if not isinstance(body, list):
            return
        if block_index >= len(body):
            raise HighlightRangeError("block_index is outside the version's body")
        block = block_text(body[block_index])
        if block is None:
            return
        # Offsets count UTF-16 code units (§9.1: JavaScript string lengths),
        # not Python code points — an astral character is two units here
        # and one there, so slice the UTF-16 encoding, never the str.
        units = block.encode("utf-16-le")
        if end_offset * 2 > len(units):
            raise HighlightRangeError("end_offset is outside the marked block")
        try:
            marked = units[start_offset * 2 : end_offset * 2].decode("utf-16-le")
        except UnicodeDecodeError:
            raise HighlightRangeError("quote does not match the marked range") from None
        if marked != quote:
            raise HighlightRangeError("quote does not match the marked range")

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
