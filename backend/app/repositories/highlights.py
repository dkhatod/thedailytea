"""Marks in the margin, captured by the reader who made them (ADR-0014).

`create` is idempotent on the range: marking the same words twice returns the
existing mark, and a second comment on that range joins the first separated by a
blank line instead of being dropped.

The stored mark — its row shape, its range rule and the list/edit/delete — is
`app.repositories.highlight_marks`, which `HighlightRepository` inherits.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import text

from app.core.highlights import Highlight, HighlightNotFound, HighlightOriginError
from app.repositories.highlight_marks import HighlightMarks, highlight_from_row, verify_range
from app.repositories.item_versions import ItemVersionRead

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

_CREATE = text(_CREATE_SQL)
_ONE = text(_ONE_SQL)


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


class HighlightRepository(HighlightMarks):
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

        Capture verifies the range, the origin edition (foreign is 404, owned but
        unprinted is 422) and snapshots title/url/source-name now.
        """
        version = await ItemVersionRead(self._session, user_id=self.user_id).get(item_version_id)
        verify_range(version.payload, block_index, start_offset, end_offset, quote)
        origin_edition_id: uuid.UUID | None = None
        if edition_id is not None:
            state = await self._session.scalar(
                text(
                    "SELECT CASE"
                    " WHEN NOT EXISTS (SELECT 1 FROM editions"
                    "  WHERE id = :edition_id AND user_id = :user_id) THEN 0"
                    " WHEN EXISTS (SELECT 1 FROM edition_items"
                    "  WHERE user_id = :user_id AND edition_id = :edition_id"
                    "  AND item_version_id = :item_version_id) THEN 2"
                    " ELSE 1 END"
                ),
                {
                    "user_id": self._user_id,
                    "edition_id": edition_id,
                    "item_version_id": item_version_id,
                },
            )
            if state != 2:
                raise HighlightNotFound() if state == 0 else HighlightOriginError()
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
            return highlight_from_row(record), True
        existing = await self._session.execute(_ONE, params)
        found = existing.mappings().first()
        if found is None:
            raise HighlightNotFound()
        current = highlight_from_row(found)
        joined = _join_comment(current.note, note)
        if joined is not None:
            return await self.edit(current.id, colour=None, note=joined), False
        return current, False
