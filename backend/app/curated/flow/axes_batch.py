"""Pre-compute the independent axis-trial ranks over the fan-out, in the editor's order.

Split out of `flow/arrange.py` (which sat at its recorded budget) so the walk's trial loop and
its batch stay small readers. A trial's rank is a pure compose of the trial at the pinned step,
independent of every other trial; a trial the incumbent's printed shape already matches is
never composed. The parent consumes the results in its own order and keeps its exact cost
ledger, so a batch can never move the winner or the findings.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any


def precompute_ranks(
    executor: Any,
    budgeted: Sequence[Any],
    *,
    printable: Callable[[Any], bool],
    rank_trial: Callable[[int], tuple[int, tuple[float, ...], Any]],
) -> dict[int, tuple[tuple[float, ...], Any]]:
    """Every non-print-alike trial's rank, in chunks over the fan-out executor."""
    precomputed: dict[int, tuple[tuple[float, ...], Any]] = {}
    width = max(1, int(getattr(executor, "width", 1)))
    if executor is None or width <= 1:
        return precomputed
    pending = [
        index for index, (trial, _axis) in enumerate(budgeted) if printable(trial)
    ]
    if len(pending) <= 1:
        return precomputed
    chunks = [pending[i::width] for i in range(min(width, len(pending)))]

    def measure(chunk: list[int]) -> list[tuple[int, tuple[float, ...], Any]]:
        return [rank_trial(index) for index in chunk]

    measured = executor.map(
        [(lambda chunk=chunk: measure(chunk)) for chunk in chunks]
    )
    for chunk_out in measured:
        for index, trial_rank, kept in chunk_out:
            precomputed[index] = (trial_rank, kept)
    return precomputed
