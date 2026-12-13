"""A mark in the margin, as a value (ADR-0014, reader-rebuild-design.md Stories and annotations).

A highlight anchors on one body block and a character range inside it, never on a
document offset: body text is a list of typed blocks (ADR-0010) and a split story
prints a *range* of blocks (ADR-0013 §11), so a document offset would shift when
a part boundary moved. The quote travels with the mark so a reader never loses it
to a re-render.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.core.errors import AppError


class HighlightNotFound(AppError):
    """No such mark, or no mark of this reader's — deliberately the same answer."""

    code = "not_found"
    http_status = 404

    def __init__(self) -> None:
        super().__init__("highlight not found")


class HighlightRangeError(AppError):
    """The range does not name text this version actually has (slice E3).

    Offsets are over the rendered block text; a mark whose range falls
    outside its block, or whose quote is not the slice it names, would
    promise bytes that were never verified at capture.
    """

    code = "highlight_range"
    http_status = 422

    def __init__(self, detail: str) -> None:
        super().__init__(detail)


class HighlightTextError(AppError):
    """The quote or comment carries a NUL byte Postgres text cannot store.

    A mark on a text-bearing block is already refused as a range mismatch
    when its quote is not the slice it names; a mark on a textless block
    keeps the client's quote unchecked, and a comment is never checked
    against the block at all — so the text itself is refused at capture
    instead of reaching the insert as a 500. The value is never echoed.
    """

    code = "highlight_text"
    http_status = 422

    def __init__(self) -> None:
        super().__init__("highlight text cannot contain a NUL byte")


class HighlightOriginError(AppError):
    """The claimed origin edition did not print this version (slice E2)."""

    code = "highlight_origin"
    http_status = 422

    def __init__(self) -> None:
        super().__init__("this version did not print in that edition")


def block_text(block: Any) -> str | None:
    """The rendered text of one payload body block, or None when it has none.

    The reader's offsets are over DOM text (selection.ts measures the
    Range inside the block element), so the server verifies against the
    same concatenation: a block's `text`, or a list block's items run
    together with no separator, as textContent does. Blocks with no text
    (images) return None and their marks keep the client's quote.
    """
    if not isinstance(block, dict):
        return None
    text_value = block.get("text")
    if isinstance(text_value, str):
        return text_value
    items = block.get("items")
    if isinstance(items, list):
        parts: list[str] = []
        for item in items:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
            else:
                return None
        return "".join(parts)
    return None


COLOURS = ("amber", "sky", "rose", "sage")
DEFAULT_COLOUR = "amber"


@dataclass(frozen=True)
class Highlight:
    """One marked range on one version of one item."""

    id: uuid.UUID
    item_version_id: uuid.UUID
    block_index: int
    start_offset: int
    end_offset: int
    quote: str
    colour: str
    note: str | None
    created_at: datetime
