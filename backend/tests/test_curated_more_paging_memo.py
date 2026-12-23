"""Falsifiers for the More paging memo and its bounded span solver."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, cast

from app.curated.flow.furniture import more_fit, more_paging
from app.curated.flow.furniture.more_fit import _Unit


@dataclass(frozen=True)
class _Part:
    height_px: int
    y_px: int = 0


def _unit(
    height: int,
    *,
    lead: int = 0,
    starts: bool = False,
    source: str = "",
    hold: int = 0,
) -> _Unit:
    return _Unit(
        cast(Any, (_Part(height),)),
        (),
        starts=starts,
        source=source,
        hold=hold,
        lead=lead,
    )


def test_unit_height_is_measured_once_and_stays_hashed_by_identity(monkeypatch) -> None:
    calls = 0
    real = more_fit.height_of

    def counting(parts):
        nonlocal calls
        calls += 1
        return real(parts)

    monkeypatch.setattr(more_fit, "height_of", counting)
    unit = _Unit(cast(Any, (_Part(11), _Part(7, y_px=5))), ())
    before = hash(unit)
    assert unit.height() == 12
    assert unit.height() == 12
    assert calls == 1
    assert hash(unit) == before
    twin = replace(unit)
    assert twin == unit
    assert hash(twin) == before
    assert twin.height() == 12


def test_unit_height_recomputes_when_parts_change(monkeypatch) -> None:
    calls = 0
    real = more_fit.height_of

    def counting(parts):
        nonlocal calls
        calls += 1
        return real(parts)

    monkeypatch.setattr(more_fit, "height_of", counting)
    first = _unit(9)
    second = replace(first, parts=cast(Any, (_Part(40),)))
    assert first.height() == 9
    assert second.height() == 40
    assert first.height() == 9
    assert calls == 2


def _naive_paginate(
    units,
    head,
    continued,
    nonlast_limit,
    last_limit,
    columns,
    denom,
    column_top,
    kicker_of=None,
    tail_limit=None,
    tail_top=None,
    floor=more_paging.FLOOR_FILL,
):
    remaining = list(units)
    count = len(remaining)
    if not count:
        return []
    cache = {}

    def kicker(source):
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
            cols, overflow = more_paging._fit(
                remaining[start:end], nonlast_limit, columns, use_kicker
            )
            if overflow:
                break
            if cols is None:
                continue
            if more_paging._fill(column_top, cols, denom) < floor:
                continue
            candidate_pages = already + 1
            candidate_cost = costs[start] + more_paging._cost(
                cols, nonlast_limit, columns, column_top
            )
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
        cols, overflow = more_paging._fit(tail, limit, columns, use_kicker)
        if overflow or cols is None:
            continue
        total_pages = already + 1
        tail_rows = sum(1 for unit in tail if not unit.starts)
        penalty = 1_000_000_000.0 if tail_rows == 1 and count > 1 else 0.0
        total_cost = costs[start] + more_paging._cost(cols, limit, columns, top) + penalty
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
        cols, _overflow = more_paging._fit(remaining[begin:end], limit, columns, use_kicker)
        if cols is None:
            return None
        out.append((page_head, cols))
    return out


def test_fast_paginate_matches_the_reference_solver_across_layouts() -> None:
    head = _unit(20)
    continued = _unit(14)
    kicker = _unit(9)

    def kicker_of(source: str) -> _Unit:
        return replace(kicker, source=source)

    for columns in (1, 2):
        for count in (1, 2, 3, 5, 9):
            units = [
                _unit(
                    10 + (index * 7) % 23,
                    lead=index % 4,
                    starts=(index % 4 == 0),
                    source=f"src{index % 3}",
                    hold=(2 if index % 4 == 0 and count > 4 else 1 if index % 4 == 0 else 0),
                )
                for index in range(count)
            ]
            units[0] = replace(units[0], starts=False, hold=0)
            for kicker_of_arg in (None, kicker_of):
                fast = more_paging.paginate(
                    units,
                    head,
                    continued,
                    70,
                    60,
                    columns,
                    400,
                    20,
                    kicker_of=kicker_of_arg,
                    tail_limit=55,
                    tail_top=14,
                )
                slow = _naive_paginate(
                    units,
                    head,
                    continued,
                    70,
                    60,
                    columns,
                    400,
                    20,
                    kicker_of=kicker_of_arg,
                    tail_limit=55,
                    tail_top=14,
                )
                assert fast == slow
