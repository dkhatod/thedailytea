"""The contents' also-today cast and the day's weights (ADR-0088 amendment 27).

One responsibility: add the sales pitch below the desk rows, from the same plan the
front reads. The fitter may drop this whole band before it drops a desk row.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import EditorialPlan, format_minutes
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..desks import reading_minutes
from ..keyed import keyed
from .cover_cast import cast as cover_cast_rows
from .desk_contents import Tail
from .page import render, stack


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
    """The contents' also-today cast and the day's weights, both from the same plan.

    `compact` is the fit's last move: a frame too short for the day's own furniture
    keeps the desk rows and their minutes, not a second-page sales pitch.
    """
    if compact:
        return ()
    out: list[Tail] = []
    rows = cover_cast_rows(style, plan, facts, pages).rows
    if rows:
        out.append(
            (
                "contents:also",
                render(
                    style,
                    "contents-also-head",
                    {"contents.label": style.labels.get("contents.also_today", "Also today")},
                    frame.content_px,
                    cuts,
                    type_scale=frame.type_scale,
                ),
            )
        )
        for row in rows[:4]:
            out.append(
                (
                    "contents:also",
                    render(
                        style,
                        "contents-also-row",
                        {
                            "also.number": str(row.number),
                            "also.title": row.title,
                            "also.meta": row.meta,
                        },
                        frame.content_px,
                        cuts,
                        type_scale=frame.type_scale,
                    ),
                )
            )
    weights = [
        (desk, reading_minutes(plan.ledger, desk.desk_id, desk.given_minutes))
        for desk in plan.desks
    ]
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
            shown = shown if "min" in shown else f"{shown} min"
            # The row states the desk's printed minutes, so it carries the ledger key it
            # read (amendment 10 §1: a printed minute with no key is a refusal waiting).
            number = (
                plan.ledger.numbers.get(f"desk.{desk.desk_id}.printed")
                if plan.ledger is not None
                else None
            )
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
