"""Paginate the measured More units by fit, fill floor and balanced tail."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from .more_fit import _Unit

FLOOR_FILL = 0.85


def _column_height(units: Sequence[_Unit]) -> int:
    return sum(unit.height() for unit in units) + sum(unit.lead for unit in units[:-1])


def _held_height(units: Sequence[_Unit], count: int) -> int:
    return _held_from(units, 0, len(units), count)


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


def _held_from(units: Sequence[_Unit], start: int, end: int, count: int) -> int:
    total = 0
    seen = 0
    last_height = 0
    last_lead = 0
    index = start
    while index < end and seen < count:
        unit = units[index]
        index += 1
        if unit.starts:
            continue
        if seen:
            total += last_height + last_lead
        height = unit.height()
        total += height
        last_height = height
        last_lead = unit.lead
        seen += 1
    return total


def _held_span(
    heights: Sequence[int],
    leads: Sequence[int],
    starts: Sequence[bool],
    start: int,
    end: int,
    count: int,
) -> int:
    total = 0
    seen = 0
    last_height = 0
    last_lead = 0
    index = start
    while index < end and seen < count:
        if not starts[index]:
            if seen:
                total += last_height + last_lead
            height = heights[index]
            total += height
            last_height = height
            last_lead = leads[index]
            seen += 1
        index += 1
    return total


def _with_row_at(
    starts: Sequence[bool], holds: Sequence[int], col_start: int, pos: int, end: int
) -> tuple[int, int]:
    if pos <= col_start or not starts[pos - 1]:
        return pos, pos - 1
    needed = holds[pos - 1]
    rows = 0
    last_row = -1
    while pos < end and (starts[pos] or rows < needed):
        if not starts[pos]:
            rows += 1
            last_row = pos
        pos += 1
        if rows and rows >= needed:
            break
    return pos, (last_row if rows else pos - 1)


_Span = tuple[
    list[int], list[int], list[bool], list[int], list[str], list[int], dict[str, int] | None
]
_ColumnSpan = tuple[int, int, int]


def _balanced_span(
    span: _Span, start: int, end: int, per_column: int, columns: int
) -> tuple[int, int, int, bool, bool]:
    heights, leads, starts, holds, sources, combined, kickers = span
    pos = start
    tallest = 0
    used = 0
    nonempty = False
    bad = False
    end_lead = leads[end - 1]
    cp_end = combined[end]
    for column in range(columns):
        if pos >= end:
            continue
        col_start = pos
        share = (cp_end - combined[pos] - end_lead) / (columns - column)
        height = 0
        while pos < end:
            candidate = height + (leads[pos - 1] if pos > col_start else 0) + heights[pos]
            if pos > col_start and (candidate > per_column or height >= share):
                break
            if (
                pos > col_start
                and candidate > share
                and candidate - share >= share - height
                and end - pos > 1
            ):
                break
            height = candidate
            pos += 1
        if pos > col_start and starts[pos - 1]:
            needed = holds[pos - 1]
            rows = 0
            last_row = -1
            while pos < end and (starts[pos] or rows < needed):
                if not starts[pos]:
                    rows += 1
                    last_row = pos
                pos += 1
                if rows and rows >= needed:
                    break
            last = last_row if rows else pos - 1
        else:
            last = pos - 1
        if col_start < pos:
            nonempty = True
            if starts[last]:
                bad = True
            col_height = combined[pos] - combined[col_start] - leads[last]
            if kickers is not None:
                if not starts[col_start] and sources[col_start]:
                    col_height += kickers[sources[col_start]]
                if col_height > per_column:
                    bad = True
            if col_height > tallest:
                tallest = col_height
            used += col_height
    return pos, tallest, used, bad, nonempty


def _take_span(
    span: _Span, start: int, end: int, per_column: int, columns: int
) -> tuple[list[_ColumnSpan], int]:
    heights, leads, starts, holds, _sources, _combined, _kickers = span
    out: list[_ColumnSpan] = []
    pos = start
    for _column in range(columns):
        col_start = pos
        height = 0
        while pos < end:
            before = leads[pos - 1] if pos > col_start else 0
            held = (
                leads[pos] + _held_span(heights, leads, starts, pos + 1, end, holds[pos])
                if starts[pos]
                else 0
            )
            needed = before + heights[pos] + held
            if height + needed > per_column:
                if pos > col_start:
                    break
                return [], col_start
            height += before + heights[pos]
            pos += 1
        pos, last = _with_row_at(starts, holds, col_start, pos, end)
        out.append((col_start, pos, last))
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
    first_limit: int | None = None,
    cont_top: int | None = None,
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
    heights = [unit.height() for unit in remaining]
    leads = [unit.lead for unit in remaining]
    head_flags = [unit.starts for unit in remaining]
    holds = [unit.hold for unit in remaining]
    sources = [unit.source for unit in remaining]
    combined = [0] * (count + 1)
    suffix_rows = [0] * (count + 1)
    for index in range(count):
        combined[index + 1] = combined[index] + heights[index] + leads[index]
    for index in range(count - 1, -1, -1):
        suffix_rows[index] = suffix_rows[index + 1] + (0 if head_flags[index] else 1)
    kickers: dict[str, int] | None = None
    if use_kicker is not None:
        kickers = {}
        for source in dict.fromkeys(sources):
            if source:
                unit = use_kicker(source)
                kickers[source] = unit.height() + unit.lead
    max_kicker = max(kickers.values(), default=0) if kickers is not None else 0
    span: _Span = (heights, leads, head_flags, holds, sources, combined, kickers)

    def measure(start: int, end: int, limit: int) -> tuple[int, int, int]:
        total = combined[end] - combined[start] - leads[end - 1]
        if columns > 1 and total <= limit * columns:
            pos, tallest, used, bad, nonempty = _balanced_span(span, start, end, limit, columns)
            if pos == end:
                if bad:
                    return 1, 0, 0
                if not nonempty:
                    return 0, 0, 0
                return 2, tallest, used
        took, left = _take_span(span, start, end, limit, columns)
        if left != end:
            return 0, 0, 0
        nonempty = False
        for col_start, col_end, last in took:
            if col_start < col_end:
                nonempty = True
                if head_flags[last]:
                    return 1, 0, 0
        if not nonempty:
            return 0, 0, 0
        tallest = 0
        used = 0
        for col_start, col_end, last in took:
            if col_start == col_end:
                continue
            height = combined[col_end] - combined[col_start] - leads[last]
            if kickers is not None:
                if not head_flags[col_start] and sources[col_start]:
                    height += kickers[sources[col_start]]
                if height > limit:
                    return 1, 0, 0
            if height > tallest:
                tallest = height
            used += height
        return 2, tallest, used

    fill_floor = floor * denom - column_top if denom > 0 else None
    min_height = min(heights)
    pages: list[int | None] = [None] * (count + 1)
    costs: list[float] = [0.0] * (count + 1)
    prev: list[int | None] = [None] * (count + 1)
    pages[0] = 0
    for start in range(count):
        already = pages[start]
        if already is None:
            continue
        page_limit = first_limit if start == 0 and first_limit is not None else nonlast_limit
        page_top = column_top if start == 0 or cont_top is None else cont_top
        for end in range(start + 1, count):
            if fill_floor is not None and min_height > 0:
                span_height = combined[end] - combined[start]
                if span_height + max_kicker < fill_floor and span_height + max_kicker <= page_limit:
                    continue
            state, tallest, used = measure(start, end, page_limit)
            if state == 0:
                break
            if state == 1:
                continue
            fill = (page_top + tallest) / denom if denom > 0 else 1.0
            if fill < floor:
                continue
            candidate_pages = already + 1
            empty = max(page_limit * columns - used, 0)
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
        limit = first_limit if index == 0 and first_limit is not None else nonlast_limit
        if last:
            limit = last_limit if index == 0 or tail_limit is None else tail_limit
        cols, _overflow = _fit(remaining[begin:end], limit, columns, use_kicker)
        if cols is None:
            return None
        out.append((page_head, cols))
    return out
