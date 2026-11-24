"""The grid: cells in one row agree, and a row prints as many as the page has columns.

The page kit's grid rule (owner, 16 November, "a quarter-page cell must look like a quarter"):
cells laid side by side in one row share one top, one bottom and one byline height, and a
grid row that prints fewer cells than the page's columns leaves an empty cell. This module
owns those two checks and nothing else; `critic.rhythm` states them among a spread's failures
and `critic.fill` owns the cells' own measurements.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from app.curated.contracts.page_plan import Page
from app.curated.contracts.style import Frame

from .fill import Cell, cells_of
from .geometry import column_spans
from .piece import Block, blocks_of
from .rules.base import Context, RuleRow, _row

#: Cells in one row agree within a pixel, a row is read at a four-pixel tolerance, and a page
#: needs this many cell-width blocks before its rows are a grid at all.
ALIGN_PX = 1
ROW_TOLERANCE_PX = 4
GRID_MIN_CELLS = 3


def rows(blocks: Sequence[Block], *, minimum: int = 2) -> list[list[Block]]:
    """Blocks grouped into rows: same top within the tolerance, and side by side."""
    rows: list[list[Block]] = []
    for block in sorted(blocks, key=lambda one: (one.y_px, one.x_px)):
        for row in rows:
            if abs(row[0].y_px - block.y_px) <= ROW_TOLERANCE_PX and all(
                _apart(one, block) for one in row
            ):
                row.append(block)
                break
        else:
            rows.append([block])
    return [row for row in rows if len(row) >= minimum]


def _apart(first: Block, second: Block) -> bool:
    """Whether two blocks stand beside each other rather than over each other."""
    return (
        min(first.x_px + first.w_px, second.x_px + second.w_px) - max(first.x_px, second.x_px) <= 0
    )


def misaligned(pages: Sequence[Page]) -> list[RuleRow]:
    """The seventh check: the cells of one row share a top, a foot and a byline height.

    The row is read at the cell level, not the piece level: a tall cell beside a column of
    stacked briefs is one row when the column's own run ends on the tall cell's foot. A
    piece-level reading paired the tall cell with the stack's *first* brief and called a
    page misaligned whose rules actually agreed (the live day's pp. 6, 7 and 9).
    """
    failures: list[RuleRow] = []
    for page in pages:
        for band in cell_bands(page):
            tops = [one.top for one in band]
            feet = [one.foot for one in band]
            credits = [one.credit_y for one in band if one.credit_y is not None]
            top = max(tops) - min(tops)
            foot = max(feet) - min(feet)
            byline = max(credits) - min(credits) if len(credits) > 1 else 0
            if max(top, foot, byline) > ALIGN_PX:
                failures.append(
                    _row(
                        "rhythm.misaligned",
                        page.n,
                        cells=len(band),
                        top_px=top,
                        bottom_px=foot,
                        byline_px=byline,
                        allowed_px=ALIGN_PX,
                    )
                )
    return failures


@dataclass
class _Run:
    """One column's cells between two shared feet: the cell the reader sees in that column."""

    x: int
    right: int
    top: int
    foot: int
    credit_y: int | None = None

    @classmethod
    def of(cls, cell: Cell) -> _Run:
        return cls(cell.x, cell.right, cell.top, cell.foot, cell.credit_y)

    def absorb(self, cell: Cell) -> None:
        """Take a cell stacked under this one in the same column: one run, one foot."""
        self.top = min(self.top, cell.top)
        self.foot = max(self.foot, cell.foot)
        if self.credit_y is None:
            self.credit_y = cell.credit_y


def cell_bands(page: Page) -> list[list[_Run]]:
    """The page's rows, read as the cells a make-up desk draws side by side.

    A column's stacked cells are one run, and a run ends where the page's cells share a foot
    (`_boundaries`): the cell beside a tall tile is the whole column of briefs, not its first
    or last row. The runs of one vertical segment are grouped into bands, and an overlapping
    run (a full-measure band above or below) stands in a band of its own and is not compared.
    """
    cells = cells_of(page)
    if not cells:
        return []
    boundaries = _boundaries(cells)
    bands: list[list[_Run]] = []
    for segment in _segments(cells, boundaries):
        for band in _side_by_side(_runs(segment)):
            if len(band) > 1:
                bands.append(band)
    return bands


def _boundaries(cells: Sequence[Cell]) -> list[int]:
    """The feet two side-by-side cells end on together: they close a row of the page."""
    ordered = sorted(cells, key=lambda one: one.foot)
    boundaries: list[int] = []
    index = 0
    while index < len(ordered):
        last = index
        while last + 1 < len(ordered) and ordered[last + 1].foot - ordered[index].foot <= ALIGN_PX:
            last += 1
        cluster = ordered[index : last + 1]
        if len(cluster) > 1 and any(
            _beside(one, other) for at, one in enumerate(cluster) for other in cluster[at + 1 :]
        ):
            boundaries.append(max(one.foot for one in cluster))
        index = last + 1
    return boundaries


def _segments(cells: Sequence[Cell], boundaries: Sequence[int]) -> list[list[Cell]]:
    """The cells between two shared feet, in page order: one row's worth of a page."""
    buckets: dict[int | None, list[Cell]] = {}
    for cell in cells:
        end = next((one for one in boundaries if cell.foot <= one + ALIGN_PX), None)
        buckets.setdefault(end, []).append(cell)
    return [buckets[key] for key in sorted(buckets, key=lambda key: (key is None, key or 0))]


def _runs(cells: Sequence[Cell]) -> list[_Run]:
    """A segment's cells as one run per column, in reading order."""
    runs: list[_Run] = []
    for cell in sorted(cells, key=lambda one: (one.x, one.right, one.top)):
        for run in runs:
            if abs(run.x - cell.x) <= ALIGN_PX and abs(run.right - cell.right) <= ALIGN_PX:
                run.absorb(cell)
                break
        else:
            runs.append(_Run.of(cell))
    return runs


def _side_by_side(runs: Sequence[_Run]) -> list[list[_Run]]:
    """Runs grouped into rows: the runs of a band begin together and stand beside each other."""
    bands: list[list[_Run]] = []
    for run in sorted(runs, key=lambda one: (one.x, one.right)):
        for band in bands:
            if abs(run.top - band[0].top) <= ROW_TOLERANCE_PX and all(
                _beside(one, run) for one in band
            ):
                band.append(run)
                break
        else:
            bands.append([run])
    return bands


class _Span(Protocol):
    """Anything with a left and a right edge: a cell or a column of cells."""

    @property
    def x(self) -> int: ...

    @property
    def right(self) -> int: ...


def _beside(first: _Span, second: _Span) -> bool:
    """Whether two boxes stand beside each other rather than over each other."""
    return min(first.right, second.right) - max(first.x, second.x) <= 0


def empty_cells(pages: Sequence[Page], frame: Frame) -> list[RuleRow]:
    """The eighth check: a grid row prints as many cells as the page has columns."""
    columns = len(frame.columns_px)
    spans = column_spans(frame)
    failures: list[RuleRow] = []
    for page in pages:
        blocks = blocks_of(page)
        cells = [one for one in blocks if _is_cell(one, frame)]
        if len(cells) < GRID_MIN_CELLS:
            continue
        for row in rows(cells, minimum=1):
            filled = {_column_of(one, spans) for one in row}
            missing = [index for index in range(columns) if index not in filled]
            band_top = min(one.y_px for one in row)
            band_bottom = max(one.y_px + one.h_px for one in row)
            empty = [
                index
                for index in missing
                if not _occupied(spans[index], band_top, band_bottom, blocks)
            ]
            if empty:
                failures.append(
                    _row(
                        "rhythm.empty_cell",
                        page.n,
                        cells=len(row),
                        columns=columns,
                        row_top_px=band_top,
                    )
                )
    return failures


def _is_cell(block: Block, frame: Frame) -> bool:
    """Whether a block is the width of one of the frame's columns, within a pixel."""
    return any(abs(block.w_px - width) <= ALIGN_PX for width in frame.columns_px)


def _column_of(block: Block, spans: Sequence[tuple[int, int]]) -> int:
    """Which column a block stands in: the one it overlaps most."""
    return max(
        range(len(spans)),
        key=lambda index: (
            min(block.x_px + block.w_px, spans[index][0] + spans[index][1])
            - max(block.x_px, spans[index][0])
        ),
    )


def _occupied(span: tuple[int, int], top: int, bottom: int, blocks: Sequence[Block]) -> bool:
    """Whether anything prints in a column's band, so the cell is not empty."""
    left, width = span
    return any(
        min(one.x_px + one.w_px, left + width) - max(one.x_px, left) > 0
        and min(one.y_px + one.h_px, bottom) - max(one.y_px, top) > 0
        for one in blocks
    )


def empty_cells_of(ctx: Context) -> list[RuleRow]:
    """The rule-set form of the eighth check, so an empty cell is a finding before a cost.

    The check itself is unchanged (`empty_cells`); this is the adapter the rule set runs
    (owner decision 13: the faults the owner named fail a gate before eye review), and its
    code keeps the family's own prefix, `rhythm.empty_cell`, because that is the name the
    pour's score has charged since the check was written.
    """
    return empty_cells(ctx.plan.pages, ctx.frame)
