"""The weighted koma partition: a rectangle split into cells by their own weights.

The primitive is geometry only (ORDER P3). It takes a rectangle, one weight per item (a
double cell states 2), a gutter, a minimum cell width and, when the material states it,
one aspect preference (height / width) per item. It returns the cells and the reason it
states. No section, show, number or cinema fact lives here: a style row states the
weights and the aspects, and the caller measures what each cell prints.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.curated.contracts.common import Reason


@dataclass(frozen=True)
class Cell:
    """One placed cell: the item it prints and the box it prints in."""

    index: int
    x_px: int
    y_px: int
    w_px: int
    h_px: int


@dataclass(frozen=True)
class Partition:
    """The cells, how many rows they took, and the structured reason for the split."""

    cells: tuple[Cell, ...]
    rows: int
    reason: Reason | None = None


def weights_for(base: Sequence[float], facts: Sequence[float]) -> list[float]:
    """Each item's weight: its column's base share times its own fact (a double cell)."""
    return [
        (base[index] if index < len(base) else 1.0) * (facts[index] if index < len(facts) else 1.0)
        for index in range(len(facts))
    ]


def partition(
    rect: tuple[int, int, int, int],
    weights: Sequence[float],
    *,
    columns: int,
    gutter_px: int = 0,
    row_gap_px: int = 0,
    min_cell_px: int = 0,
    aspects: Sequence[float | None] | None = None,
    fill_height: int | None = None,
    row_heights: Sequence[int] | None = None,
    template: Sequence[float] | None = None,
) -> Partition:
    """Split `rect` into weighted cells: `columns` across, each row as tall as it needs.

    A cell's width is its weight's share of the row. `min_cell_px` is the narrowest a cell
    may print: a row that cannot give every cell that width states the reason instead of
    printing a sliver. A row's height is `fill_height` when the style states one, else the
    tallest aspect preference (`height / width`) in the row, else the rect's own room.
    """
    x0, y0, width, height = rect
    columns = max(1, columns)
    # The grid's own column template: a short last row keeps its column's width instead of
    # stretching its one cell across the page (the phone's third show printed 390 px wide).
    grid = list(template or weights)[:columns]
    grid += [1.0] * (columns - len(grid))
    count = len(weights)
    if count == 0:
        return Partition((), 0, None)
    rows = -(-count // columns)
    row_heights = (
        list(row_heights)
        if row_heights is not None
        else _row_heights(
            rows, height, row_gap_px, fill_height, aspects, columns, width, gutter_px, grid
        )
    )
    cells: list[Cell] = []
    index = 0
    y = y0
    for row in range(rows):
        row_weights = list(weights[row * columns : (row + 1) * columns])
        row_aspects = (
            list(aspects[row * columns : (row + 1) * columns]) if aspects is not None else None
        )
        columns_x = _columns(
            x0,
            width,
            row_weights,
            gutter_px,
            min_cell_px,
            row_heights[row],
            row_aspects,
            columns,
            grid,
        )
        for cx, cw in columns_x:
            if index >= count:
                break
            cells.append(Cell(index, cx, y, cw, row_heights[row]))
            index += 1
        y += row_heights[row] + row_gap_px
    reason = Reason(
        kind="layout",
        code="layout.koma.partition",
        params={
            "rows": rows,
            "columns": columns,
            "weights": ",".join(f"{one:g}" for one in weights),
            "widths": ",".join(str(one.w_px) for one in cells),
        },
    )
    return Partition(tuple(cells), rows, reason)


def _row_heights(
    rows: int,
    height: int,
    row_gap_px: int,
    fill_height: int | None,
    aspects: Sequence[float | None] | None,
    columns: int,
    width: int,
    gutter_px: int,
    grid: Sequence[float],
) -> list[int]:
    """Each row's height: the stated fill, the tallest preferred aspect, or the rect's room."""
    if fill_height is not None:
        return [max(1, fill_height) for _ in range(rows)]
    room = max(1, height - row_gap_px * (rows - 1))
    if aspects is None:
        share = max(1, room // rows)
        return [share for _ in range(rows)]
    heights: list[int] = []
    for row in range(rows):
        row_aspects = list(aspects[row * columns : (row + 1) * columns])
        widths = column_widths(width, grid, gutter_px)
        tallest = 0
        for cell_width, aspect in zip(widths, row_aspects, strict=False):
            if aspect:
                tallest = max(tallest, round(cell_width * aspect))
        heights.append(max(1, tallest or room // rows))
    return heights


def column_widths(width: int, weights: Sequence[float], gutter_px: int) -> list[int]:
    """The row's widths by weight, the last taking the rounding remainder."""
    count = len(weights)
    if count == 0:
        return []
    available = max(0, width - gutter_px * (count - 1))
    total = sum(weights) or 1.0
    out: list[int] = []
    used = 0
    for index, weight in enumerate(weights):
        if index == count - 1:
            out.append(max(1, width - used))
        else:
            one = max(1, round(available * weight / total))
            out.append(one)
            used += one + gutter_px
    return out


def _columns(
    x0: int,
    width: int,
    weights: Sequence[float],
    gutter_px: int,
    min_cell_px: int,
    row_height: int,
    aspects: Sequence[float | None] | None,
    columns: int,
    template: Sequence[float],
) -> list[tuple[int, int]]:
    """One row's `(x, width)` per cell, on the grid's own column template.

    The column widths are a property of the grid, not of how many cells this row happens
    to hold: a wall's last row leaves its empty column empty instead of stretching its one
    cell across the page (the phone's third show printed 390 px wide).
    """
    widths = column_widths(width, list(template)[:columns], gutter_px)[: len(weights)]
    if min_cell_px:
        widths = [max(min_cell_px, one) for one in widths]
    out: list[tuple[int, int]] = []
    x = x0
    for one in widths:
        out.append((x, one))
        x += one + gutter_px
    return out


__all__ = ["Cell", "Partition", "column_widths", "partition", "weights_for"]
