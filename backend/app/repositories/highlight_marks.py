"""What a stored mark is: its row shape, the rule its range obeys, the reads that keep it.

The stored side of `app.repositories.highlights`: every statement filters by
`user_id`, another reader's mark is not "forbidden" but absent (`edit` and
`delete` raise `HighlightNotFound`, the route answers 404), and listing is by
item version because that is what a page draws. `HighlightRepository` inherits
`HighlightMarks` and adds capture.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import RowMapping

from app.core.highlights import Highlight, HighlightNotFound, HighlightRangeError, block_text
from app.repositories.base import BaseRepository, rowcount
from app.repositories.item_versions import ItemVersionRead

_LIST_SQL = """
    SELECT id, item_version_id, block_index, start_offset, end_offset, quote,
           colour, note, created_at
    FROM item_highlights
    WHERE user_id = :user_id AND item_version_id = :item_version_id
    ORDER BY block_index, start_offset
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

_LIST = text(_LIST_SQL)
_EDIT = text(_EDIT_SQL)
_DELETE = text(_DELETE_SQL)


def verify_range(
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


def highlight_from_row(record: RowMapping) -> Highlight:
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


class HighlightMarks(BaseRepository):
    async def list_for_version(self, item_version_id: uuid.UUID) -> list[Highlight]:
        await ItemVersionRead(self._session, user_id=self.user_id).require_owned(item_version_id)
        rows = await self._session.execute(
            _LIST,
            {"user_id": self._user_id, "item_version_id": item_version_id},
        )
        return [highlight_from_row(record) for record in rows.mappings().all()]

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
        return highlight_from_row(record)

    async def delete(self, highlight_id: uuid.UUID) -> None:
        result = await self._session.execute(
            _DELETE, {"id": highlight_id, "user_id": self._user_id}
        )
        if rowcount(result) == 0:
            raise HighlightNotFound()
