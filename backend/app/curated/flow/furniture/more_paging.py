"""Paginate the measured More units by fit, fill floor and balanced tail."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from .more_fit import _Unit

FLOOR_FILL = 0.85


def _column_height(units: Sequence[_Unit]) -> int:
    return sum(unit.height() for unit in units) + sum(unit.lead for unit in units[:-1])


def _held_height(units: Sequence[_Unit], count: int) -> int:
    rows = [unit for unit in units if not unit.starts][:count]
    return sum(unit.height() + unit.lead for unit in rows[:-1]) + sum(
        unit.height() for unit in rows
    )


def _with_its_row(taken: list[_Unit], left: list[_Unit]) -> list[_Unit]:
    while taken and taken[-1].starts:
        heads: list[_Unit] = []
        while taken and taken[-1].starts:
            heads.insert(0, taken.pop())
        needed = heads[-1].hold if heads else 0
        rows: list[_Unit] = []
        while left and (left[0].starts or len(rows) < needed):
            unit = left.pop(0)
            (rows if not unit.starts else heads).append(unit)
            if rows and len(rows) >= needed:
                break
        taken.extend([*heads, *rows])
        break
    return taken


def _take(units: list[_Unit], per_column: int) -> list[_Unit]:
    taken: list[_Unit] = []
    height = 0
    while units:
        before = taken[-1].lead if taken else 0
        held = units[0].lead + _held_height(units[1:], units[0].hold) if units[0].starts else 0
        needed = before + units[0].height() + held
        if height + needed > per_column:
            if taken:
                break
            return []
        height += before + units[0].height()
        taken.append(units.pop(0))
    return _with_its_row(taken, units)


def _balanced(
    units: list[_Unit], per_column: int, columns: int
) -> tuple[list[list[_Unit]], list[_Unit]]:
    out: list[list[_Unit]] = []
    left = list(units)
    for column in range(columns):
        if not left:
            out.append([])
            continue
        share = _column_height(left) / (columns - column)
        taken: list[_Unit] = []
        height = 0
        while left:
            candidate = height + (taken[-1].lead if taken else 0) + left[0].height()
            if taken and (candidate > per_column or height >= share):
                break
            if (
                taken
                and candidate > share
                and candidate - share >= share - height
                and len(left) > 1
            ):
                break
            height = candidate
            taken.append(left.pop(0))
        out.append(_with_its_row(taken, left))
    return out, left


def _pour(
    units: list[_Unit], per_column: int, columns: int
) -> tuple[list[list[_Unit]], list[_Unit]]:
    left = list(units)
    total = _column_height(left)
    if columns > 1 and total <= per_column * columns:
        balanced, over = _balanced(left, per_column, columns)
        if not over:
            return balanced, []
    out: list[list[_Unit]] = []
    for _column in range(columns):
        out.append(_take(left, per_column))
    return out, left


def _with_kickers(
    cols: list[list[_Unit]], limit: int, kicker_of: Callable[[str], _Unit] | None
) -> list[list[_Unit]] | None:
    if kicker_of is None:
        return cols
    out: list[list[_Unit]] = []
    for column in cols:
        if column and not column[0].starts and column[0].source:
            column = [kicker_of(column[0].source), *column]
        if _column_height(column) > limit:
            return None
        out.append(column)
    return out


def _fit(
    units: Sequence[_Unit],
    limit: int,
    columns: int,
    kicker_of: Callable[[str], _Unit] | None = None,
) -> tuple[list[list[_Unit]] | None, bool]:
    cols, carried = _pour(list(units), limit, columns)
    if carried:
        return None, True
    if not any(cols):
        return None, True
    if any(column and column[-1].starts for column in cols):
        return None, False
    with_kickers = _with_kickers(cols, limit, kicker_of)
    if with_kickers is None:
        return None, False
    return with_kickers, False


def _fill(column_top: int, cols: list[list[_Unit]], denom: int) -> float:
    tallest = max((_column_height(column) for column in cols), default=0)
    return (column_top + tallest) / denom if denom > 0 else 1.0


def _cost(cols: list[list[_Unit]], limit: int, columns: int, column_top: int) -> float:
    used = sum(_column_height(column) for column in cols) + column_top
    capacity = limit * columns + column_top
    empty = max(capacity - used, 0)
    return float(empty * empty)


def paginate(
    units: Sequence[_Unit],
    head: _Unit,
    continued: _Unit,
    nonlast_limit: int,
    last_limit: int,
    columns: int,
    denom: int,
    column_top: int,
    kicker_of: Callable[[str], _Unit] | None = None,
    tail_limit: int | None = None,
    tail_top: int | None = None,
    floor: float = FLOOR_FILL,
) -> list[tuple[_Unit, list[list[_Unit]]]] | None:
    remaining = list(units)
    count = len(remaining)
    if not count:
        return []
    cache: dict[str, _Unit] = {}

    def kicker(source: str) -> _Unit:
        if kicker_of is None:
            return _Unit((), ())
        if source not in cache:
            cache[source] = kicker_of(source)
        return cache[source]

    use_kicker = kicker if kicker_of is not None else None
    pages: list[int | None] = [None] * (count + 1)
    costs: list[float] = [0.0] * (count + 1)
    prev: list[int | None] = [None] * (count + 1)
    pages[0] = 0
    for start in range(count):
        already = pages[start]
        if already is None:
            continue
        for end in range(start + 1, count):
            cols, overflow = _fit(remaining[start:end], nonlast_limit, columns, use_kicker)
            if overflow:
                break
            if cols is None:
                continue
            if _fill(column_top, cols, denom) < floor:
                continue
            candidate_pages = already + 1
            candidate_cost = costs[start] + _cost(cols, nonlast_limit, columns, column_top)
            known = pages[end]
            if (
                known is None
                or candidate_pages < known
                or (candidate_pages == known and candidate_cost < costs[end])
            ):
                pages[end] = candidate_pages
                costs[end] = candidate_cost
                prev[end] = start
    best: tuple[int, float, int, int] | None = None
    for start in range(count):
        already = pages[start]
        if already is None:
            continue
        tail = remaining[start:count]
        limit = last_limit if start == 0 or tail_limit is None else tail_limit
        top = column_top if start == 0 or tail_top is None else tail_top
        cols, overflow = _fit(tail, limit, columns, use_kicker)
        if overflow or cols is None:
            continue
        total_pages = already + 1
        tail_rows = sum(1 for unit in tail if not unit.starts)
        penalty = 1_000_000_000.0 if tail_rows == 1 and count > 1 else 0.0
        total_cost = costs[start] + _cost(cols, limit, columns, top) + penalty
        candidate = (total_pages, total_cost, -start, start)
        if best is None or candidate < best:
            best = candidate
    if best is None:
        return None
    starts = [best[3]]
    cursor = best[3]
    while cursor:
        previous = prev[cursor]
        if previous is None:
            return None
        starts.append(previous)
        cursor = previous
    starts.reverse()
    out: list[tuple[_Unit, list[list[_Unit]]]] = []
    bounds = [*starts, count]
    for index in range(len(starts)):
        begin, end = bounds[index], bounds[index + 1]
        page_head = head if index == 0 else continued
        last = index == len(starts) - 1
        limit = nonlast_limit
        if last:
            limit = last_limit if index == 0 or tail_limit is None else tail_limit
        cols, _overflow = _fit(remaining[begin:end], limit, columns, use_kicker)
        if cols is None:
            return None
        out.append((page_head, cols))
    return out
