"""The pour: a head across the columns, then the body down one column and up the next.

Page kit §7.2: a section's head cannot break, its stream fills the first column to the
foot of the page, then the second, then the first column of the next page. This module
pours the stream, writes each column as positioned primitives, and assembles the
`PagePlan` the reader draws (contracts/page_plan.py). It measures only the two
continuation lines: every other primitive arrives with its parts already measured.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.curated.contracts.page_plan import BlockRef, Page, PagePlan, Primitive, TextLine
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut, break_lines

from .blocks import Part
from .columns import Item, fill_column
from .errors import FlowError
from .plan import Edition, page_plan
from .write import column_primitives, head_primitives


def place(
    *,
    style: Style,
    frame: Frame,
    head: Sequence[Part],
    items: Sequence[Item],
    cuts: Mapping[str, Cut],
    edition: Edition,
) -> PagePlan:
    """Pour `items` through `frame`'s columns under `head`, and return the page plan."""
    top = frame.margin_top_px
    bottom = frame.height_px - frame.margin_bottom_px
    spacing = style.tokens.spacing_px
    head_height = _stack_height(head, spacing[1] if head else 0)
    starts_page = (
        style.sections[edition.section].starts_page if edition.section in style.sections else False
    )

    pending = list(items)
    index = 0
    pages: list[Page] = []
    while index < len(pending):
        page_n = len(pages) + 1
        continued_from: int | None = None
        primitives: list[Primitive] = []
        y = top
        if page_n == 1:
            primitives.extend(head_primitives(head, frame, top))
            y = top + head_height + spacing[2]
        elif pages:
            continued_from = pages[-1].n
            primitives.append(
                _label(
                    style,
                    cuts,
                    "continue.from",
                    continued_from,
                    frame,
                    _At(x_px=frame.margin_left_px, y_px=top, w_px=frame.content_px),
                )
            )
            y = top + frame.line_px
        columns = _fill_page(pending, index, frame, y, bottom, page_n)
        index = columns.index
        for written in columns.built:
            primitives.extend(written)
        continued_on = page_n + 1 if columns.reserved else None
        if continued_on is not None:
            last = len(frame.columns_px) - 1
            primitives.append(
                _label(
                    style,
                    cuts,
                    "continue.on",
                    continued_on,
                    frame,
                    _At(
                        x_px=_column_x(frame, last),
                        y_px=bottom - frame.line_px,
                        w_px=frame.columns_px[last],
                    ),
                )
            )
        deepest = max(columns.bottoms)
        pages.append(
            Page(
                n=page_n,
                role="body",
                section=edition.section,
                stock=starts_page and page_n == 1,
                air=starts_page and page_n == 1,
                slack_px=max(bottom - deepest - (frame.line_px if continued_on else 0), 0),
                primitives=primitives,
                blocks=_blocks_on(primitives, edition.item_id),
                feats=[edition.item_id],
                continued_from=continued_from,
                continued_on=continued_on,
            )
        )
    return page_plan(style, frame, pages, edition)


def _stack_height(parts: Sequence[Part], gap_px: int) -> int:
    """How tall a stacked run of parts is, counting the style's gap between them."""
    if not parts:
        return 0
    return sum(part.glue_px + part.height_px for part in parts) + gap_px * (len(parts) - 1)


@dataclass(frozen=True)
class _At:
    """Where a standalone line draws."""

    x_px: int
    y_px: int
    w_px: int


@dataclass(frozen=True)
class _Columns:
    """One page's columns: built, how deep they reach, and where the pour stands."""

    built: list[list[Primitive]]
    bottoms: list[int]
    index: int
    reserved: bool


def _fill_page(
    pending: list[Item], index: int, frame: Frame, y: int, bottom: int, page_n: int
) -> _Columns:
    """Fill every column of a page from `pending`; hold the foot line for the label."""
    built: list[list[Primitive]] = []
    bottoms: list[int] = []
    last = len(frame.columns_px) - 1
    reserved = False
    for column in range(len(frame.columns_px)):
        height = bottom - y
        start = index
        fill = fill_column(pending, start, height)
        continues = bool(fill.held) or fill.next_index < len(pending)
        if column == last and continues and fill.items:
            # The body needs a line at the column foot for `Continued on page N`, so the
            # last column is filled again with that line held back.
            fill = fill_column(pending, start, height - frame.line_px)
            reserved = True
        index = _hold(pending, fill.next_index, fill.held)
        primitives, deepest = column_primitives(
            fill.items, _column_x(frame, column), y, frame.columns_px[column]
        )
        built.append(primitives)
        bottoms.append(deepest)
    if not any(built):
        raise FlowError(f"nothing fits page {page_n}: the first item is taller than a column")
    return _Columns(built, bottoms, index, reserved)


def _hold(pending: list[Item], index: int, held: Sequence[Item]) -> int:
    """Put a quote held back at the front of what is left: it opens the next column."""
    pending[index:index] = list(held)
    return index


def _column_x(frame: Frame, column: int) -> int:
    """The left edge of a column: the margins, the columns before it, and the gutters."""
    return frame.margin_left_px + sum(frame.columns_px[:column]) + frame.gutter_px * column


def _label(
    style: Style, cuts: Mapping[str, Cut], words: str, n: int, frame: Frame, at: _At
) -> Primitive:
    """`Continued on page N` / `Continued from page N`, in the style's own words."""
    spec = style.types["meta"]
    cut_id = style.fonts[spec.cut].metrics_id
    text = style.labels[words].replace("{n}", str(n))
    lines = break_lines(text, cuts[cut_id], spec.size_px, at.w_px)
    return Primitive(
        type="text",
        x_px=at.x_px,
        y_px=at.y_px,
        w_px=at.w_px,
        h_px=frame.line_px,
        role="label",
        cut=cut_id,
        size_px=spec.size_px,
        line_px=frame.line_px,
        lines=[TextLine(text=line.text, width_px=math.ceil(line.width_px)) for line in lines],
    )


def _blocks_on(primitives: Sequence[Primitive], item_id: str) -> list[BlockRef]:
    """The block groups this page prints, each with its part of the whole (contract §2.2)."""
    seen: list[BlockRef] = []
    for primitive in primitives:
        if primitive.block_index is None or primitive.line_index != 0:
            continue
        seen.append(
            BlockRef(
                group_id=f"{item_id}:{primitive.block_index}",
                item_id=item_id,
                part=1,
                of_parts=1,
            )
        )
    return seen
