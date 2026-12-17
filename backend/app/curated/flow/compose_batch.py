"""One candidate's scale steps: the first here, the rest measured in forked workers.

Split out of `flow/book.py` (which sat at its recorded budget) so the drawer's memo key and the
batch's transfer rule stay small readers. The first step composes in the parent, warming the
request's memo before the fan-out forks; children return `(step, charge)` only, so no composed
paper crosses a pipe unless the winner is a later step, which the parent then composes.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style


def batch_steps(
    composed_at: Callable[..., PagePlan],
    workers: Any,
    style: Style,
    chosen: Any,
    facts: Mapping[str, Any],
    cuts: Mapping[str, Any],
    frame: Any,
    step_list: Sequence[float],
    cost_fn: Callable[[PagePlan, float, Style, Any], float],
) -> tuple[list[tuple[float, float]], PagePlan, float, float]:
    """One candidate's scale steps: first step here, the rest measured in children.

    The first step composes in the parent, so the request's memo is warm before the
    fan-out forks (children inherit it) and the winner — nearly always the style's
    first step — needs no transfer back. Children return `(step, charge)` only: no
    composed paper crosses a pipe unless the winner is a later step, which the parent
    then composes itself with the memo already warm. Charges come back in step order.
    """
    first, *rest = step_list
    first_paper = composed_at(style, chosen, facts, cuts, frame, first)
    charges: dict[float, float] = {first: cost_fn(first_paper, first, style, frame)}
    if rest:
        width = max(1, int(getattr(workers, "width", 1)))
        chunks = [rest[index::width] for index in range(min(width, len(rest)))]

        def measure(chunk: Sequence[float]) -> list[tuple[float, float]]:
            return [
                (
                    step,
                    cost_fn(
                        composed_at(style, chosen, facts, cuts, frame, step),
                        step,
                        style,
                        frame,
                    ),
                )
                for step in chunk
            ]

        tasks = [(lambda chunk=chunk: measure(chunk)) for chunk in chunks]
        for chunk_out in workers.map(tasks):
            for step, charged in chunk_out:
                charges[step] = charged
    winner = first
    for step in step_list:
        if charges[step] < charges[winner]:
            winner = step
    paper = (
        first_paper if winner == first else composed_at(style, chosen, facts, cuts, frame, winner)
    )
    ordered = [(step, charges[step]) for step in step_list]
    return ordered, paper, winner, charges[winner]


def serial_steps(
    composed_at: Callable[..., PagePlan],
    style: Style,
    chosen: Any,
    facts: Mapping[str, Any],
    cuts: Mapping[str, Any],
    frame: Any,
    step_list: Sequence[float],
    cost_fn: Callable[[PagePlan, float, Style, Any], float],
) -> tuple[list[tuple[float, float]], PagePlan, float, float]:
    """Measure the scale steps serially, for a direct caller whose compose carries no batch.

    Same charges, winner (earliest step on a tie) and return shape as `batch_steps`; the
    caller records the ledger.
    """
    charges: list[tuple[float, float]] = []
    papers: dict[float, PagePlan] = {}
    for step in step_list:
        drawn = composed_at(style, chosen, facts, cuts, frame, step)
        papers[step] = drawn
        charges.append((step, cost_fn(drawn, step, style, frame)))
    by_step = dict(charges)
    winner = min(step_list, key=lambda one: by_step[one])
    return charges, papers[winner], winner, by_step[winner]
