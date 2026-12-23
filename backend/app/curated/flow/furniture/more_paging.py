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


def _span_height(prefix_h: list[int], prefix_lead: list[int], start: int, end: int) -> int:
    if end <= start:
        return 0
    heights = prefix_h[end] - prefix_h[start]
    leads = prefix_lead[end - 1] - prefix_lead[start] if end - 1 > start else 0
    return heights + leads


def _held_from(units: Sequence[_Unit], start: int, end: int, count: int) -> int:
    total = 0
    leads = 0
    seen = 0
    previous = 0
    index = start
    while index < end and seen < count:
        unit = units[index]
        if not unit.starts:
            if seen:
                leads += previous
            total += unit.height()
            previous = unit.lead
            seen += 1
        index += 1
    return total + leads if seen else 0


def _with_row_at(
    taken: list[_Unit], units: Sequence[_Unit], pos: int, end: int
) -> tuple[list[_Unit], int]:
    while taken and taken[-1].starts:
        heads: list[_Unit] = []
        while taken and taken[-1].starts:
            heads.insert(0, taken.pop())
        needed = heads[-1].hold if heads else 0
        rows: list[_Unit] = []
        while pos < end and (units[pos].starts or len(rows) < needed):
            unit = units[pos]
            pos += 1
            (rows if not unit.starts else heads).append(unit)
            if rows and len(rows) >= needed:
                break
        taken.extend([*heads, *rows])
        break
    return taken, pos


def _balanced_span(
    units: Sequence[_Unit],
    prefix_h: list[int],
    prefix_lead: list[int],
    start: int,
    end: int,
    per_column: int,
    columns: int,
) -> tuple[list[list[_Unit]], int]:
    out: list[list[_Unit]] = []
    pos = start
    for column in range(columns):
        if pos >= end:
            out.append([])
            continue
        share = _span_height(prefix_h, prefix_lead, pos, end) / (columns - column)
        taken: list[_Unit] = []
        height = 0
        while pos < end:
            front = units[pos]
            candidate = height + (taken[-1].lead if taken else 0) + front.height()
            if taken and (candidate > per_column or height >= share):
                break
            if (
                taken
                and candidate > share
                and candidate - share >= share - height
                and end - pos > 1
            ):
                break
            height = candidate
            taken.append(front)
            pos += 1
        taken, pos = _with_row_at(taken, units, pos, end)
        out.append(taken)
    return out, pos


def _take_span(
    units: Sequence[_Unit], start: int, end: int, per_column: int, columns: int
) -> tuple[list[list[_Unit]], int]:
    out: list[list[_Unit]] = []
    pos = start
    for _column in range(columns):
        taken: list[_Unit] = []
        height = 0
        while pos < end:
            front = units[pos]
            before = taken[-1].lead if taken else 0
            held = front.lead + _held_from(units, pos + 1, end, front.hold) if front.starts else 0
            needed = before + front.height() + held
            if height + needed > per_column:
                if taken:
                    break
                return [], pos
            height += before + front.height()
            taken.append(front)
            pos += 1
        taken, pos = _with_row_at(taken, units, pos, end)
        out.append(taken)
    return out, pos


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
    prefix_h = [0] * (count + 1)
    prefix_lead = [0] * (count + 1)
    suffix_rows = [0] * (count + 1)
    for index, unit in enumerate(remaining):
        prefix_h[index + 1] = prefix_h[index] + unit.height()
        prefix_lead[index + 1] = prefix_lead[index] + unit.lead
    for index in range(count - 1, -1, -1):
        suffix_rows[index] = suffix_rows[index + 1] + (0 if remaining[index].starts else 1)
    kicker_extra_cache: dict[str, int] = {}

    def kicker_extra(source: str) -> int:
        extra = kicker_extra_cache.get(source)
        if extra is None:
            unit = use_kicker(source) if use_kicker is not None else _Unit((), ())
            extra = unit.height() + unit.lead
            kicker_extra_cache[source] = extra
        return extra

    def measure(start: int, end: int, limit: int) -> tuple[int, int, int]:
        total = _span_height(prefix_h, prefix_lead, start, end)
        cols: list[list[_Unit]] | None = None
        if columns > 1 and total <= limit * columns:
            balanced, over = _balanced_span(
                remaining, prefix_h, prefix_lead, start, end, limit, columns
            )
            if over == end:
                cols = balanced
        if cols is None:
            took, left = _take_span(remaining, start, end, limit, columns)
            if left != end:
                return 0, 0, 0
            cols = took
        if not any(cols):
            return 0, 0, 0
        if any(column and column[-1].starts for column in cols):
            return 1, 0, 0
        tallest = 0
        used = 0
        for column in cols:
            height = _column_height(column)
            if use_kicker is not None and column and not column[0].starts and column[0].source:
                height += kicker_extra(column[0].source)
                if height > limit:
                    return 1, 0, 0
            if height > tallest:
                tallest = height
            used += height
        return 2, tallest, used

    pages: list[int | None] = [None] * (count + 1)
    costs: list[float] = [0.0] * (count + 1)
    prev: list[int | None] = [None] * (count + 1)
    pages[0] = 0
    for start in range(count):
        already = pages[start]
        if already is None:
            continue
        for end in range(start + 1, count):
            state, tallest, used = measure(start, end, nonlast_limit)
            if state == 0:
                break
            if state == 1:
                continue
            fill = (column_top + tallest) / denom if denom > 0 else 1.0
            if fill < floor:
                continue
            candidate_pages = already + 1
            empty = max(nonlast_limit * columns - used, 0)
            candidate_cost = costs[start] + float(empty * empty)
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
        limit = last_limit if start == 0 or tail_limit is None else tail_limit
        top = column_top if start == 0 or tail_top is None else tail_top
        state, tallest, used = measure(start, count, limit)
        if state != 2:
            continue
        total_pages = already + 1
        tail_rows = suffix_rows[start]
        penalty = 1_000_000_000.0 if tail_rows == 1 and count > 1 else 0.0
        empty = max(limit * columns + top - (used + top), 0)
        total_cost = costs[start] + float(empty * empty) + penalty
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
