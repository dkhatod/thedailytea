"""The two cheaper ways to find a step fit, as pure functions over a recorded cost curve.

Kept apart from `fit_showcase.py` for one reason: a policy over a five-point curve needs no
engine, no corpus and no pydantic, so its falsifier runs in milliseconds and cannot be confused
with a measurement. The engine's own numbers reach it as arguments (`scale_px`, `page_px` are
`arrangement_cost`'s weights, which the caller reads from the style).

- **prune**: a step cannot beat the incumbent when its floor already reaches it.
- **descent**: probe a start step, walk one scale notch downhill, stop when neither neighbour is
  cheaper.

Both answer with a *subset of the ladder*, which is what the caller can express as a shorter
`style.fit.scale_steps`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from itertools import pairwise


def cheapest(curve: Mapping[float, float]) -> float:
    """The step a curve would keep: cheapest wins, and the scale order breaks a tie."""
    return min(sorted(curve), key=lambda step: (curve[step], step))


def minima(costs: Sequence[float]) -> int:
    """How many bottoms a curve has, a plateau counted once, each end against its neighbour.

    Two or more is what a descent cannot survive: it stops in the valley it fell into.
    """
    found = 0
    index = 0
    while index < len(costs):
        end = index
        while end + 1 < len(costs) and costs[end + 1] == costs[index]:
            end += 1
        left = costs[index - 1] if index > 0 else None
        right = costs[end + 1] if end + 1 < len(costs) else None
        if (left is None or costs[index] < left) and (right is None or costs[index] < right):
            found += 1
        index = end + 1
    return found


def classify(curve: Mapping[float, float]) -> str:
    """What shape a cost curve has, in the words the verdict needs."""
    costs = [curve[step] for step in sorted(curve)]
    if not costs:
        return "no curve"
    low = min(costs)
    if low > 0 and (max(costs) - low) / low <= 0.01:
        return "flat within 1%"
    signs = [
        0 if after == before else (1 if after > before else -1) for before, after in pairwise(costs)
    ]
    signs = [sign for sign in signs if sign]
    if not signs:
        return "flat"
    stops = sum(1 for index, sign in enumerate(signs[1:], 1) if sign != signs[index - 1])
    bottoms = minima(costs)
    if bottoms >= 2:
        return f"{bottoms} valleys"
    if stops == 0:
        return "monotone up" if signs[-1] > 0 else "monotone down"
    if stops == 1:
        return "one dip" if signs[0] < 0 else "one hump"
    return f"{stops} stops"


def floor_of(scale_px: float, page_px: float) -> Callable[[float], float]:
    """The least a step can cost: its scale charge plus one body page's charge.

    `arrangement_cost._cost` charges `|step| * scale` and at least one body page at `page` each,
    and every other term is non-negative, so this bounds the true cost from below, never above.
    """
    return lambda step: abs(step) * scale_px + page_px


def pruned_steps(
    curve: Mapping[float, float], ladder: Sequence[float], floor: Callable[[float], float]
) -> list[float]:
    """The steps one candidate would compose under "skip what cannot beat the incumbent".

    Sequential in the ladder's own order, because that order is the tie-break: a step is kept
    only when it is strictly cheaper, and the walk keeps a step only when `cost < best`, so a
    step whose floor merely *reaches* the incumbent has already lost. Over-composing never
    changes a winner, so the union across candidates is a sound edition-wide ladder.
    """
    if len(curve) < len(ladder):
        return list(ladder)  # a settle pass records one point, and one point projects nothing
    kept: list[float] = []
    best = float("inf")
    for step in ladder:
        if floor(step) >= best:
            continue
        kept.append(step)
        best = min(best, curve.get(step, float("inf")))
    return kept


def pruned(
    curves: Iterable[Mapping[float, float]],
    ladder: Sequence[float],
    floor: Callable[[float], float],
) -> list[float]:
    """One edition-wide ladder for B: the union of what each candidate would compose."""
    kept: set[float] = set()
    for curve in curves:
        kept.update(pruned_steps(curve, ladder, floor))
    return [step for step in ladder if step in kept]


def neighbours(step: float, ladder: Sequence[float]) -> list[float]:
    """The steps one scale notch either side of `step`, in the scale parameter's own order."""
    ordered = sorted(ladder)
    if step not in ordered:
        return []
    index = ordered.index(step)
    return [ordered[index + off] for off in (-1, 1) if 0 <= index + off < len(ordered)]


def descent(curve: Mapping[float, float], start: float, ladder: Sequence[float]) -> list[float]:
    """Probe the start, then walk downhill one notch at a time, stopping when neither is better."""
    visited = [start]
    current = start
    while True:
        around = [step for step in neighbours(current, ladder) if step in curve]
        for step in around:
            if step not in visited:
                visited.append(step)
        better = [step for step in around if curve[step] < curve[current]]
        if not better:
            return visited
        current = min(better, key=lambda step: curve[step])


def descended(
    curves: Iterable[Mapping[float, float]], start: float, ladder: Sequence[float]
) -> list[float]:
    """The union of what each candidate's descent would compose, in the ladder's own order."""
    visited: set[float] = set()
    for curve in curves:
        if start in curve:
            visited.update(descent(curve, start, ladder))
    return [step for step in ladder if step in visited]


def failures() -> list[str]:
    """Everything a broken policy would have to fail, on surfaces whose answer is known.

    The two-valley case is the falsifier: a descent that starts at 0 stops at +0.5 while the
    cheapest step is -1, which is the class of day C cannot survive. A self-test that cannot
    report this line proves nothing.

    The prune cases carry the engine's own money (thousands of px), never a shape-only
    five-point curve: a cost below `floor_of(1500, 200)` cannot come out of `_cost`, and an
    assertion that prunes one of those would be measuring the fixture, not the bound.
    """
    scale = [-1.0, -0.5, 0.0, 0.5, 1.0]  # the scale parameter's order, for a descent
    order = [0.0, 0.5, -0.5, 1.0, -1.0]  # `style.fit.scale_steps`'s order, the tie-break
    one_dip = {-1.0: 118.0, -0.5: 113.0, 0.0: 118.0, 0.5: 119.0, 1.0: 120.0}
    two_valleys = {-1.0: 100.0, -0.5: 160.0, 0.0: 150.0, 0.5: 110.0, 1.0: 300.0}
    unhelpful: list[str] = []

    walked = descent(one_dip, 0.0, scale)
    if cheapest({step: one_dip[step] for step in walked}) != -0.5:
        unhelpful.append(f"one dip from 0 should reach -0.5, it walked {walked}")

    walked = descent(two_valleys, 0.0, scale)
    landed = cheapest({step: two_valleys[step] for step in walked})
    if landed != 0.5:
        unhelpful.append(f"two valleys from 0 should stop at +0.5, it walked {walked}")
    if landed == cheapest(two_valleys):
        unhelpful.append("two valleys did not falsify the descent: it found the global step")

    if classify(one_dip) != "one dip":
        unhelpful.append(f"one dip classified as {classify(one_dip)!r}")
    if classify(two_valleys) != "2 valleys":
        unhelpful.append(f"two valleys classified as {classify(two_valleys)!r}")
    if classify(dict.fromkeys(scale, 100.0)) != "flat within 1%":
        unhelpful.append("a flat surface is not flat within 1%")
    if classify({-1.0: 300.0, -0.5: 200.0, 0.0: 150.0, 0.5: 140.0, 1.0: 130.0}) != "monotone down":
        unhelpful.append("a falling surface is not monotone down")

    floor = floor_of(1500.0, 200.0)
    # `live-2026-11-16`'s own curve: a full day is 10^5 px, an order above every floor, so a
    # prune that shortens this ladder is already unsound.
    full_day = {0.0: 118572.0, 0.5: 119322.0, -0.5: 113541.0, 1.0: 120072.0, -1.0: 116832.0}
    if pruned_steps(full_day, order, floor) != order:
        unhelpful.append("a full day's ladder was pruned, which means the bound went above cost")
    # A small day: only the first step survives, and it is the cheapest one.
    small = {0.0: 900.0, 0.5: 3000.0, -0.5: 2000.0, 1.0: 5000.0, -1.0: 4000.0}
    if pruned_steps(small, order, floor) != [0.0]:
        unhelpful.append(
            f"a small day should prune to the first step, got {pruned_steps(small, order, floor)}"
        )
    if any(floor(step) > cost for step, cost in full_day.items()):
        unhelpful.append("the floor bound was above the true cost, which is the unsound direction")

    for shape, curve in (("one dip", one_dip), ("two valleys", two_valleys)):
        subset = descended([curve], -1.0, scale)
        if curve[cheapest(curve)] < min(curve[step] for step in subset):
            unhelpful.append(f"a descent on {shape} lost the true minimum")
    return unhelpful
