"""A mark in the margin, as a value (ADR-0014, reader-rebuild-design.md Stories and annotations).

A highlight anchors on one body block and a character range inside it, never on a
document offset: body text is a list of typed blocks (ADR-0010) and a split story
prints a *range* of blocks (ADR-0013 §11), so a document offset would shift when
a part boundary moved. The quote travels with the mark so a reader never loses it
to a re-render. The capture contract — the refusals and the block-text check —
lives in `app.core.highlight_capture` and is re-exported here.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from app.core.highlight_capture import HighlightNotFound as HighlightNotFound
from app.core.highlight_capture import HighlightOriginError as HighlightOriginError
from app.core.highlight_capture import HighlightRangeError as HighlightRangeError
from app.core.highlight_capture import HighlightTextError as HighlightTextError
from app.core.highlight_capture import block_text as block_text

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
