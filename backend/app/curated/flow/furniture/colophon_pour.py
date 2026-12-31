"""The colophon's column pour: measured units into columns without overflow or orphans."""

from __future__ import annotations

from typing import Any


def pour(units: list[Any], per_column: int, columns: int) -> tuple[list[list[Any]], list[Any]]:
    """Fill the columns to their measured foot, never ending one on a section head."""
    left = list(units)
    total = sum(unit.height() for unit in left)
    if columns > 1 and total <= per_column * columns:
        balanced: list[list[Any]] = []
        for column in range(columns):
            share = sum(unit.height() for unit in left) / (columns - column)
            taken: list[Any] = []
            height = 0
            while left and (height + left[0].height() <= share or not taken):
                if height and height + left[0].height() > share:
                    break
                height += left[0].height()
                taken.append(left.pop(0))
            # why: a head must open the next column with its rows, never orphan one row · D138
            column_units = _with_two_rows(_with_its_row(taken, left, per_column), left)
            column_units = _never_one_row_over(column_units, left, per_column)
            balanced.append(column_units)
        if not left:
            return balanced, []
        left = [unit for column in balanced for unit in column]
    out: list[list[Any]] = []
    for _ in range(columns):
        taken = []
        height = 0
        while left:
            needed = left[0].height() + (_first_row(left) if left[0].starts else 0)
            if taken and height + needed > per_column:
                break
            height += left[0].height()
            taken.append(left.pop(0))
        out.append(_never_one_row_over(_with_its_row(taken, left, per_column), left, per_column))
    return out, left


def _with_its_row(taken: list[Any], left: list[Any], limit: int) -> list[Any]:
    """A column that ends on a head borrows its first row, or gives the head back.

    A head with one row under it and the rest of its rows in the next column orphans that
    row: the reader turns the column and meets the rows with no head above them. So the head
    keeps two rows in its own column, or it opens the next column whole (_with_two_rows).
    A borrow never pushes the column past the page's measured room.
    """
    while taken and taken[-1].starts:
        if left and not left[0].starts:
            if sum(one.height() for one in taken) + left[0].height() <= limit:
                taken.append(left.pop(0))
                break
            left.insert(0, taken.pop())
            continue
        if left:
            left.insert(0, taken.pop())
            continue
        taken.pop()
    return taken


def _never_one_row_over(taken: list[Any], left: list[Any], limit: int) -> list[Any]:
    """A list never turns the column on its last row: that row alone is an orphan.

    Every pour path ends a column through here (GAP-27), so the rule has one author; the
    borrow never exceeds the page's measured room.
    """
    if (
        left
        and not left[0].starts
        and (len(left) == 1 or left[1].group != left[0].group)
        and sum(one.height() for one in taken) + left[0].height() <= limit
    ):
        taken.append(left.pop(0))
    return taken


def _with_two_rows(taken: list[Any], left: list[Any]) -> list[Any]:
    """A head that ends a column with fewer than two rows takes them to the next column."""
    if not left:
        return taken
    heads = [index for index, unit in enumerate(taken) if unit.starts]
    if not heads:
        return taken
    head = heads[-1]
    if head == 0 or len(taken) - head - 1 >= 2:
        return taken
    left[:0] = taken[head:]
    del taken[head:]
    return taken


def _first_row(units: list[Any]) -> int:
    for unit in units[1:3]:
        if not unit.starts:
            return unit.height()
    return 0
