"""Column fill helpers for a composed page: when one spine cell must span the page measure.

A lone brief row on a fresh two-column page, or a picture zone that fell back to a brief row
and stands alone, spans the measure instead of leaving half a page of air beside it (blind
F-004/F-008). The helpers read the page host's own geometry and blocks, so the rule lives
beside the spine measure that decides the columns.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import Any

from .block_parts import Part
from .measure.block_layout import height_of
from .page_templates import BRIEF_BLOCK, Frame, Spine
from .spine import SPINE_HOLE_PX, Measured, moved


def leaves_column_short(page: Any, measured: Measured, out: Sequence[Part], top: int) -> bool:
    """Whether one spine band would leave the page's other column high and dry.

    A one-column spine is a rest when the page has one column of ink: that is how a quiet
    day ends. It is a hole when both columns have already printed and this band carries
    one of them past the other by more than the reader's allowance, and a lone cell on a
    fresh two-column page is half a page of air beside it.
    """
    if page.content_px <= page.column_px or len(measured.cells) != 1:
        return False
    ink = [part for part in measured.parts if part.type != "rule" and part.item_id]
    if not ink:
        return False
    band_left = max(part.x_px for part in ink) < page.column_px
    prior = [
        part.y_px + part.height_px
        for part in out
        if part.type != "rule" and part.item_id and (part.x_px < page.column_px) != band_left
    ]
    if not prior:
        return True
    return top + max(part.y_px + part.height_px for part in ink) - max(prior) > SPINE_HOLE_PX


def span_short_column(
    page: Any, measured: Measured, frame: Frame, top: int, room: int
) -> tuple[list[Part], list[str], int] | None:
    """A one-column brief band's rows, set at the page measure so both columns end.

    The band's own rows are already copyfitted to a column; their words are re-set at
    the page measure with the same line counts, so the page spends no extra words and
    no extra pages. Only a brief column may do this: a picture or digest column never
    changes kind to reach a datum (the Law of Modular Purity, r10). A picture zone that
    had no still and fell back to a brief row may span too.
    """
    if not isinstance(frame, Spine) or not measured.taken:
        return None
    ink = [part for part in measured.parts if part.type != "rule" and part.item_id]
    if not ink:
        return None
    column = frame.left if max(part.x_px for part in ink) < page.column_px else frame.right
    if not column:
        return None
    zone = column[-1]
    item_id = measured.taken[0] if measured.taken else ""
    if (
        item_id
        and zone.needs == "picture"
        and not any(part.type == "picture" and part.item_id == item_id for part in measured.parts)
    ):
        row_block = page.format.row_block if page.format is not None else BRIEF_BLOCK
        zone = replace(
            zone,
            block=row_block,
            needs="text",
            slot="row" if page.format is not None else None,
        )
    if not (
        zone.fit == "brief"
        or zone.block == BRIEF_BLOCK
        or (page.format is not None and zone.block == page.format.row_block)
    ):
        return None
    span = replace(zone, span=2)
    rows: list[Part] = []
    y = 0
    for item_id in measured.taken:
        rendered = page.block_parts(
            span, item_id, page.content_px, lines=page.fill_lines.get(item_id)
        )
        if not rendered:
            return None
        height = height_of(rendered)
        rows.extend(moved(rendered, 0, top + y, item_id, page.group_of(item_id)))
        y += height
    if not y or y > room:
        return None
    page.note_drawn(rows)
    return rows, list(measured.taken), y
