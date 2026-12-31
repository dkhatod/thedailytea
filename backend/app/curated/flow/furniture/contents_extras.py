"""The day's weights band under the contents' desk rows (ADR-0088 amendment 27).

One responsibility: draw how the day is weighted, from the same plan the front reads. The
fitter may drop this whole band before it drops a desk row.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import EditorialPlan, format_minutes
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import MIN_PRINTED_MINUTES
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..desk_format import reading_minutes
from ..keyed import keyed
from .desk_contents import Tail
from .page_build import render, stack


def extras(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    pages: Mapping[str, int],
    *,
    compact: bool = False,
) -> tuple[Tail, ...]:
    """The day's weights, from the plan the front reads.

    `compact` is the fit's last move: a frame too short for the day's own furniture keeps the
    desk rows and their minutes, not the weights band under them.
    """
    if compact:
        return ()
    out: list[Tail] = []
    weights = []
    for desk in plan.desks:
        key = f"desk.{desk.desk_id}.read"
        settled = (
            plan.ledger.number(key).value
            if plan.ledger is not None and key in plan.ledger.numbers
            else 0
        )
        value = (
            settled
            if settled > 0
            else reading_minutes(plan.ledger, desk.desk_id, desk.given_minutes)
        )
        weights.append((desk, value))
    weights = [(desk, value) for desk, value in weights if value > 0]
    if weights:
        out.append(
            (
                "contents:weights",
                render(
                    style,
                    "contents-weights-head",
                    {
                        "contents.label": style.labels.get(
                            "contents.weights", "How the day is weighted"
                        )
                    },
                    frame.content_px,
                    cuts,
                    type_scale=frame.type_scale,
                ),
            )
        )
        top = max(value for _desk, value in weights)
        for desk, value in weights:
            shown = format_minutes(value)
            if not shown:
                shown = format_minutes(MIN_PRINTED_MINUTES)
            shown = shown if "min" in shown else f"{shown} min"
            # The row states the desk's printed minutes, so it carries the ledger key it
            # read (amendment 10 §1: a printed minute with no key is a refusal waiting).
            key = (
                f"desk.{desk.desk_id}.read"
                if plan.ledger is not None
                and f"desk.{desk.desk_id}.read" in plan.ledger.numbers
                and plan.ledger.number(f"desk.{desk.desk_id}.read").value > 0
                else f"desk.{desk.desk_id}.printed"
            )
            number = plan.ledger.numbers.get(key) if plan.ledger is not None else None
            parts = render(
                style,
                "contents-weight-row",
                {"weight.name": desk.name, "weight.value": keyed(number, shown)},
                frame.content_px,
                cuts,
                type_scale=frame.type_scale,
            )
            bar_px = max(12, round(frame.content_px * 0.62 * value / top))
            parts = stack(
                [
                    parts,
                    render(
                        style,
                        "contents-weight-bar",
                        {},
                        bar_px,
                        cuts,
                        type_scale=frame.type_scale,
                    ),
                ]
            )
            out.append(("contents:weight", parts))
    return tuple(out)
