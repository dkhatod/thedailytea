"""Turning a decided paper into rows (docs/composition.md §7).

`ComposeService` decides; this module writes the shape of what it decided.
Two jobs live here and nowhere else: **the columns** (an item row is a page, a
cut row is a reason list, a seen row is a URL watermark) and **the order of the
writes** (edition, items, cuts, seen rows, then the counters and the geometry).

The repositories own the statements; this module owns the values. It never
commits: the caller (worker, test) owns the transaction, so a failure un-writes
nothing twice.
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from app.composition.layout import Placement
from app.composition.pipeline import ItemRef
from app.repositories.editions import EditionWriteRepo, PoolCandidate
from app.services.composer_record import check_binding

if TYPE_CHECKING:
    from app.services.compose import Composed


async def write_edition(writes: EditionWriteRepo, composed: Composed) -> uuid.UUID:
    """Write a decided edition, and refuse a version whose plan is not stored."""
    check_binding(composed.composer_version, composed.composer_plan)
    await writes.insert_edition(
        edition_id=composed.edition_id,
        profile_id=composed.profile_id,
        number=composed.number,
        local_date=composed.local_date,
        composed_at=composed.composed_at,
        trigger=composed.trigger,
        frozen_layout=composed.frozen_layout,
        frozen_sources=composed.frozen_sources,
        composer_version=composed.composer_version,
        user_id=composed.user_id,
        notes=composed.notes,
        composer_plan=composed.composer_plan,
        composer_reasons=composed.composer_reasons,
    )
    await writes.add_items(composed.item_rows)
    await writes.add_cuts(composed.cut_rows)
    await writes.mark_seen(composed.seen_rows)
    await writes.set_cut_counts(
        edition_id=composed.edition_id,
        window_cuts=composed.window_cuts,
        seen_cuts=composed.seen_cuts,
    )
    await writes.set_layout(
        edition_id=composed.edition_id,
        page_count=composed.page_count,
        geometry=composed.geometry,
        type_spec=composed.type_spec,
    )
    return composed.edition_id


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
