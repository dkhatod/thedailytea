"""The board's filling algorithm: a masonry page from what the material states.

This module owns geometry and fit and nothing else. It reads no font, no picture and no clock; it
takes the boxes a caller measured and answers with boxes a page can draw (ADR-0134 §1.5). The
whole shape of it is three rules:

1. **A column is a stack.** Cells are placed into columns of a stated width, so no cell can ever
   overlap one already placed. A strip may span every column, but only where the columns are
   level, which is the same guarantee by another name.
2. **The picture is never forced.** A cell's image box is the picture's own aspect at the column's
   width. It is never cropped, never stretched, and never printed narrower than the width its
   pixels honestly hold; a picture that cannot fit is refused with a reason, not shrunk.
3. **When the page is full, the material continues.** The first entry that does not fit ends the
   page, and the rest print on the next one in their own order (`board.page_full`). An entry that
   could never fit any page is refused once (`board.unplaced`) and the fill carries on past it.

A board that has to shrink a cell to hold a picture is a board that prints badly on every day.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.curated.contracts.board import (
    BoardBox,
    BoardCell,
    BoardEntry,
    BoardGap,
    BoardPlan,
    BoardRules,
)
from app.curated.contracts.common import Reason


@dataclass
class _Column:
    """One column's place and its running foot. Mutated as the page fills."""

    index: int
    x: int
    w: int
    y: int = 0


def columns(box: BoardBox, rules: BoardRules) -> tuple[_Column, ...]:
    """The board's columns: each share of the space the gutters leave, and the last takes the rest.

    A share is a share **of the room the columns have**, so `(0.46, 0.32, 0.22)` really is 46, 32
    and 22 percent of what is printed on. The last column is measured from its own left edge to the
    box's, so rounding never leaves a gap at the right edge.
    """
    gutters = rules.gutter_px * (len(rules.column_shares) - 1)
    room = box.w - gutters
    out: list[_Column] = []
    x = 0
    for index, share in enumerate(rules.column_shares):
        last = index == len(rules.column_shares) - 1
        w = room - (x - rules.gutter_px * index) if last else round(room * share)
        out.append(_Column(index=index, x=x, w=w))
        x += w + rules.gutter_px
    return tuple(out)


def _span_width(cols: tuple[_Column, ...], start: int, span: int, rules: BoardRules) -> int:
    """The width of `span` columns from `start`, including the gutters they swallow."""
    return sum(one.w for one in cols[start : start + span]) + rules.gutter_px * (span - 1)


def _cell_height(entry: BoardEntry, width: int, rules: BoardRules) -> int:
    """The whole cell's height at `width`: the picture, the gap, and the words."""
    if entry.aspect is None:  # the caller refuses a picture-less entry before it gets here
        raise ValueError("a cell states a picture")
    picture = max(1, round(width / entry.aspect))
    return picture + rules.block_gap_px + entry.block_h(width)


def _widths(col: _Column, rules: BoardRules) -> tuple[int, ...]:
    """The widths a cell may take inside one column: the column, then its narrow share.

    A board fills a column's last gap with a narrower picture rather than ending the page on air.
    Both widths are bounded by `min_cell_w` and by the picture's own ceiling, so a notch is never
    bought by upscaling a small picture into a wide column (ADR-0094).
    """
    narrow = max(1, round(col.w * rules.narrow_share))
    return (col.w,) if narrow >= col.w else (col.w, narrow)


def _fits_empty_page(
    entry: BoardEntry, cols: tuple[_Column, ...], box: BoardBox, rules: BoardRules
) -> bool:
    """Whether this entry could print on a page that holds nothing yet.

    A picture smaller than every column, or a cell taller than the box, can
    never fit any page: refusing it once is a fact about the material, not about the day.
    """
    if entry.aspect is None:
        return False
    ceiling = entry.ceiling_w
    return any(
        width >= rules.min_cell_w
        and (ceiling is None or width <= ceiling)
        and _cell_height(entry, width, rules) <= box.h
        for col in cols
        for width in _widths(col, rules)
    )


def _candidates(
    entry: BoardEntry,
    cols: tuple[_Column, ...],
    box: BoardBox,
    rules: BoardRules,
    placed: int,
) -> list[tuple[int, int, int]]:
    """The `(column, span, width)` triples this entry fits, in column order.

    A strip is one more candidate, offered only when every column's foot is level: a span laid
    across uneven columns would run under a cell already printed.
    """
    if entry.aspect is None:  # the caller refuses a picture-less entry before it gets here
        raise ValueError("a cell states a picture")
    ceiling = entry.ceiling_w
    out: list[tuple[int, int, int]] = []
    for col in cols:
        for width in _widths(col, rules):
            if width < rules.min_cell_w or (ceiling is not None and width > ceiling):
                continue
            if col.y + _cell_height(entry, width, rules) <= box.h:
                out.append((col.index, 1, width))
    level = max(col.y for col in cols) - min(col.y for col in cols) <= rules.balance_px
    span_width = _span_width(cols, 0, len(cols), rules)
    if (
        entry.aspect >= rules.wide_aspect
        and placed >= rules.span_all_min_cells
        and level
        and len(cols) > 1
        and (ceiling is None or span_width <= ceiling)
        and span_width >= rules.min_cell_w
        and max(col.y for col in cols) + _cell_height(entry, span_width, rules) <= box.h
    ):
        out.append((0, len(cols), span_width))
    return out


def _pick(
    candidates: list[tuple[int, int, int]], cols: tuple[_Column, ...], rules: BoardRules
) -> tuple[int, int, int]:
    """Which candidate prints: the shortest column, or the widest one (the style's `prefer`)."""
    if rules.prefer == "widest":
        return max(candidates, key=lambda c: (c[2], -cols[c[0]].y))
    return min(candidates, key=lambda c: (cols[c[0]].y, -c[2]))


def pack_page(
    entries: tuple[BoardEntry, ...],
    box: BoardBox,
    rules: BoardRules | None = None,
) -> BoardPlan:
    """Fill one page with as much of `entries` as fits, in the entries' own order."""
    rules = rules or BoardRules()
    cols = list(columns(box, rules))
    cells: list[BoardCell] = []
    gaps: list[BoardGap] = []
    reasons: list[Reason] = []
    rest: tuple[str, ...] = ()

    for index, entry in enumerate(entries):
        if entry.aspect is None:
            gaps.append(BoardGap(item_id=entry.item_id, why="no_picture"))
            reasons.append(
                Reason(
                    kind="layout",
                    code="board.unplaced",
                    params={"item": entry.item_id, "why": "no_picture"},
                )
            )
            continue

        candidates = _candidates(entry, tuple(cols), box, rules, len(cells))
        if not candidates:
            if _fits_empty_page(entry, tuple(cols), box, rules):
                # The page is full. Everything from here prints on the next page, in order.
                rest = tuple(one.item_id for one in entries[index:])
                reasons.append(
                    Reason(
                        kind="layout",
                        code="board.page_full",
                        params={"item": entry.item_id, "bottom_px": max(col.y for col in cols)},
                    )
                )
                break
            ceiling = entry.ceiling_w
            why = (
                "upscale"
                if all(width > (ceiling or 0) for col in cols for width in _widths(col, rules))
                else "no_room"
            )
            gaps.append(BoardGap(item_id=entry.item_id, why=why))
            reasons.append(
                Reason(
                    kind="layout", code="board.unplaced", params={"item": entry.item_id, "why": why}
                )
            )
            continue

        start, span, width = _pick(candidates, tuple(cols), rules)
        top = max(col.y for col in cols[start : start + span])
        picture = max(1, round(width / entry.aspect))
        block = entry.block_h(width)
        cells.append(
            BoardCell(
                item_id=entry.item_id,
                x=cols[start].x,
                y=top,
                w=width,
                h_px=picture,
                block_h=block,
                column=start,
                span=span,
            )
        )
        foot = top + picture + rules.block_gap_px + block + rules.gutter_px
        for col in cols[start : start + span]:
            col.y = foot
        reasons.append(
            Reason(
                kind="layout",
                code="board.lead" if len(cells) == 1 else "board.cell",
                params={
                    "item": entry.item_id,
                    "column": start,
                    "span": span,
                    "w_px": width,
                    "h_px": picture,
                    "block_px": block,
                },
            )
        )

    feet = [col.y - rules.gutter_px for col in cols]
    bottom = max(feet, default=0)
    # A page of one cell states its air through its rung, not through a balance it never sought.
    if len(cells) > 1 and feet and max(feet) - min(feet) > rules.balance_px:
        reasons.append(
            Reason(
                kind="layout",
                code="board.balance",
                params={"delta_px": max(feet) - min(feet), "bottom_px": bottom},
            )
        )
    gaps_named = tuple(gaps)
    return BoardPlan(
        cells=tuple(cells),
        gaps=gaps_named,
        rest=rest,
        reasons=tuple(reasons),
        bottom_px=max(0, bottom),
    )


def pack(
    entries: tuple[BoardEntry, ...],
    box: BoardBox,
    rules: BoardRules | None = None,
    *,
    max_pages: int = 6,
) -> tuple[BoardPlan, ...]:
    """Fill as many pages as the material needs, up to `max_pages`.

    A page that places nothing but refusals has already told the reader why, so the run stops
    there: a board can never loop on material that fits no page.
    """
    rules = rules or BoardRules()
    by_id = {one.item_id: one for one in entries}
    pages: list[BoardPlan] = []
    remaining = entries
    while remaining and len(pages) < max_pages:
        page = pack_page(remaining, box, rules)
        pages.append(page)
        if not page.rest:
            break
        remaining = tuple(by_id[item_id] for item_id in page.rest if item_id in by_id)
        if not page.cells:
            break
    return tuple(pages)
