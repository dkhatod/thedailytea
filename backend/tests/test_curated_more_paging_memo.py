"""Falsifiers for the More paging memo and its bounded span solver."""

from __future__ import annotations

import random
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
    counters=None,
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
            fill = more_paging._fill(column_top, cols, denom)
            if fill < floor:
                continue
            if counters is not None:
                counters["nonlast_accepted_edges"] = counters.get("nonlast_accepted_edges", 0) + 1
                if fill > counters.get("max_nonlast_fill", 0.0):
                    counters["max_nonlast_fill"] = fill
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
        if counters is not None:
            counters["tail_accepted_edges"] = counters.get("tail_accepted_edges", 0) + 1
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


def _count_span_calls(monkeypatch) -> list[int]:
    calls = [0]
    for name in ("_take_span", "_balanced_span"):
        real = getattr(more_paging, name)

        def counting(*args, real=real, **kwargs):
            calls[0] += 1
            return real(*args, **kwargs)

        monkeypatch.setattr(more_paging, name, counting)
    return calls


def _random_layout(rng: random.Random) -> dict[str, Any]:
    columns = rng.choice([1, 2, 2, 3])
    count = rng.randint(1, 12)
    units = []
    for index in range(count):
        starts = False if index == 0 else rng.random() < 0.22
        units.append(
            _unit(
                rng.randint(8, 28),
                lead=rng.randint(0, 4),
                starts=starts,
                source="" if starts else rng.choice(["", "a", "b", "c"]),
                hold=rng.choice([1, 2, 3]) if starts else 0,
            )
        )
    head = _unit(rng.randint(10, 22))
    continued = _unit(rng.randint(8, 18))
    column_top = max(head.height(), continued.height())
    nonlast_limit = rng.choice([55, 60, 65, 70, 75, 80, 90])
    last_limit = max(30, nonlast_limit - rng.choice([0, 5, 10, 15, 20]))
    denom = nonlast_limit + column_top - rng.choice([0, 0, 0, 4, 8])
    kicker_height = rng.randint(6, 12)
    kicker_lead = rng.randint(0, 2)
    kicker = (
        (lambda source: _unit(kicker_height, lead=kicker_lead, source=source))
        if rng.random() < 0.7
        else None
    )
    tail_limit = last_limit if rng.random() < 0.8 else None
    tail_top = continued.height() if tail_limit is not None else None
    return {
        "units": units,
        "head": head,
        "continued": continued,
        "nonlast_limit": nonlast_limit,
        "last_limit": last_limit,
        "columns": columns,
        "denom": denom,
        "column_top": column_top,
        "kicker_of": kicker,
        "tail_limit": tail_limit,
        "tail_top": tail_top,
    }


def test_fast_paginate_matches_the_reference_solver_across_layouts(monkeypatch) -> None:
    head = _unit(20)
    continued = _unit(14)
    kicker = _unit(9)
    calls = _count_span_calls(monkeypatch)
    counters: dict[str, float] = {}
    multipage = 0

    def kicker_of(source: str) -> _Unit:
        return replace(kicker, source=source)

    assert more_paging.paginate([], head, continued, 60, 50, 2, 74, 20) == []
    for columns in (1, 2, 3):
        for count in (0, 1, 2, 5, 9, 14):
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
            if count:
                units[0] = replace(units[0], starts=False, hold=0)
            for kicker_of_arg in (None, kicker_of):
                args = (
                    units,
                    head,
                    continued,
                    60,
                    50,
                    columns,
                    74,
                    20,
                )
                fast = more_paging.paginate(
                    *args,
                    kicker_of=kicker_of_arg,
                    tail_limit=45,
                    tail_top=14,
                )
                slow = _naive_paginate(
                    *args,
                    kicker_of=kicker_of_arg,
                    tail_limit=45,
                    tail_top=14,
                    counters=counters,
                )
                assert fast == slow
                if fast is not None and len(fast) > 1:
                    multipage += 1
    assert counters["nonlast_accepted_edges"] > 0
    assert counters["max_nonlast_fill"] >= more_paging.FLOOR_FILL
    assert multipage > 0
    assert calls[0] > 0


def test_fast_paginate_matches_reference_across_randomized_layouts(monkeypatch) -> None:
    calls = _count_span_calls(monkeypatch)
    counters: dict[str, float] = {}
    multipage = 0
    for seed in (31337, 4242, 777):
        rng = random.Random(seed)  # noqa: S311 - a fixed seed, so layouts are the same every run
        for _ in range(120):
            layout = _random_layout(rng)
            fast = more_paging.paginate(**layout)
            slow = _naive_paginate(**layout, counters=counters)
            assert fast == slow
            if fast is not None and len(fast) > 1:
                multipage += 1
    assert counters["nonlast_accepted_edges"] > 0
    assert counters["max_nonlast_fill"] >= more_paging.FLOOR_FILL
    assert multipage > 0
    assert calls[0] > 0


def _measured_layout() -> dict[str, Any]:
    rng = random.Random(1)  # noqa: S311 - a fixed seed, so the layout is the same every run
    units = []
    for index in range(160):
        starts = False if index == 0 else rng.random() < 0.22
        units.append(
            _unit(
                rng.randint(14, 34),
                lead=rng.randint(0, 5),
                starts=starts,
                source="" if starts else rng.choice(["", "a", "b", "c"]),
                hold=rng.choice([1, 2, 3]) if starts else 0,
            )
        )
    kicker = _unit(14)
    return {
        "units": units,
        "head": _unit(40),
        "continued": _unit(30),
        "nonlast_limit": 260,
        "last_limit": 220,
        "columns": 3,
        "denom": 320,
        "column_top": 40,
        "kicker_of": lambda source: replace(kicker, source=source),
        "tail_limit": 220,
        "tail_top": 30,
    }


def test_paginate_measures_units_once_per_layout(monkeypatch) -> None:
    layout = _measured_layout()
    column_calls = 0
    real_column = more_paging._column_height

    def counting_column(units):
        nonlocal column_calls
        column_calls += 1
        return real_column(units)

    monkeypatch.setattr(more_paging, "_column_height", counting_column)
    height_calls = 0
    real_height = more_fit._Unit.height

    def counting_height(self):
        nonlocal height_calls
        height_calls += 1
        return real_height(self)

    monkeypatch.setattr(more_fit._Unit, "height", counting_height)
    planned = more_paging.paginate(**layout)
    assert planned is not None and len(planned) > 1
    assert column_calls < len(layout["units"])
    assert height_calls < 8 * len(layout["units"])


def test_paginate_matches_reference_on_held_head_chain() -> None:
    units = [
        _unit(15, lead=3),
        _unit(17, lead=3, starts=True, hold=2),
        _unit(22, lead=2, source="a"),
        _unit(12, lead=1, starts=True, hold=2),
        _unit(10, lead=2, starts=True, hold=3),
        _unit(21, lead=1, source="a"),
        _unit(10, lead=2, starts=True, hold=2),
        _unit(14, lead=3, source="a"),
        _unit(12, lead=3, source="a"),
        _unit(13, lead=0, source="b"),
        _unit(10, lead=3, source="b"),
        _unit(19, lead=0, source="b"),
        _unit(22, lead=2),
        _unit(20, lead=0),
    ]
    kicker = _unit(7)

    def kicker_of(source: str) -> _Unit:
        return replace(kicker, source=source)

    args = (units, _unit(16), _unit(12), 60, 50, 2, 70, 16)
    fast = more_paging.paginate(*args, kicker_of=kicker_of, tail_limit=48, tail_top=12)
    slow = _naive_paginate(*args, kicker_of=kicker_of, tail_limit=48, tail_top=12)
    assert fast is not None and len(fast) > 1
    assert fast == slow
