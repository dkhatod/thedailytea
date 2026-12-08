"""One row's column values: an item row is a page, a cut row is a reason list.

`ComposeService` builds a row here and `edition_writer` writes it; the builders live in
their own module because they are a different job from the order of the writes. The
repositories own the statements and the writer owns the sequence, so this module owns
only what a column holds — which is the one thing a renderer can be wrong about.
"""

from __future__ import annotations

import uuid

from app.composition.layout import Placement
from app.composition.pipeline import ItemRef
from app.repositories.editions import PoolCandidate


def item_row(
    *,
    edition_id: uuid.UUID,
    user_id: uuid.UUID,
    section_key: str,
    position: int,
    ref: ItemRef,
    reasons: tuple[dict[str, object], ...],
    placement: Placement | None = None,
) -> dict[str, object]:
    """One printed item's column values, or its pointer row without a page."""
    row: dict[str, object] = {
        "edition_id": edition_id,
        "section_key": section_key,
        "position": position,
        "item_version_id": ref.item_version_id,
        # What a bounded reading unit prints (a brief's clipped headline and
        # text, a cut story's foot). The renderer draws this value; it does not
        # re-truncate (docs/page-contract.md).
        "display": dict(placement.display) if placement is not None else {},
        "reasons": list(reasons),
        "user_id": user_id,
    }
    if placement is not None:
        # The row is the page (docs/composer-design.md §14). A story longer than
        # a place prints as parts, each naming its own block range.
        row.update(
            {
                "page": placement.page,
                "row": placement.row,
                "col": placement.col,
                "col_span": placement.col_span,
                "row_span": placement.row_span,
                "block_key": placement.block_key,
                # The column carries the drawing role the schema allows
                # (main, filler, pull_quote), not the reading unit. A tile is a
                # main element of its block; its unit travels in `display`
                # (compose.walk).
                "role": "main" if placement.role == "tile" else placement.role,
                "part": placement.part,
                "parts": placement.parts,
                "block_start": placement.block_start,
                "block_end": placement.block_end,
                "continues_on_page": placement.continues_on_page,
                "continued_from_page": placement.continued_from_page,
                "lines": placement.lines,
            }
        )
    return row


def cut_row(
    *,
    edition_id: uuid.UUID,
    user_id: uuid.UUID,
    section_key: str,
    cand: PoolCandidate,
    reasons: tuple[dict[str, object], ...],
) -> dict[str, object]:
    """One left-out item: enough to name it to the reader after the fact."""
    return {
        "edition_id": edition_id,
        "section_key": section_key,
        "item_version_id": cand.ref.item_version_id,
        "source_id": cand.source_id,
        "title_snapshot": cand.title,
        "url_snapshot": cand.url,
        "reasons": list(reasons),
        "user_id": user_id,
    }
