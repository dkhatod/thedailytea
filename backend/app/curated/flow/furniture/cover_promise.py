"""The cover's opening promise: a numbered desk index and one stated why-line.

The index answers "where does today's paper go?" before the reader meets a headline:
each desk that prints owns one consecutive number, its page and its minutes from the
ledger. The why-line answers "why does today look like this?" from the edition's one
art direction. Both read decisions made elsewhere; this module draws them.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..blocks import Part
from ..desks import desk_pages
from .page import render
from .words import cover_words


@dataclass(frozen=True)
class Promise:
    """The two opening lines, and the reason the paper states them."""

    index: list[list[Part]]
    why: list[Part]
    reason: Reason


def compose(
    style: Style,
    plan: EditorialPlan,
    cuts: Mapping[str, Cut],
    frame: Frame,
    pages: Mapping[str, int],
    why: list[Part] | None = None,
) -> Promise:
    """Draw the desks that print, then the one line that says why today looks so."""
    index = index_rows(style, plan, cuts, frame, pages)
    return Promise(
        index=index,
        why=why_line(style, plan, cuts, frame) if why is None else why,
        reason=Reason(
            kind="layout",
            code="cover.opening_index" if index else "cover.opening_index_absent",
            params={"desks": len(index)},
        ),
    )


def index_rows(
    style: Style,
    plan: EditorialPlan,
    cuts: Mapping[str, Cut],
    frame: Frame,
    pages: Mapping[str, int],
) -> list[list[Part]]:
    """One row per desk that prints, numbered 1..N in the edition's desk order.

    A desk whose items never reach a page is not numbered: a skipped number is a
    promise that cannot be kept. Its minutes come from its own ledger key, never
    from the plan's estimate, so the index and the body read one authority.
    """
    starts = desk_pages(plan, pages) or {}
    rows: list[list[Part]] = []
    for desk in plan.desks:
        page = starts.get(desk.desk_id)
        if page is None:
            continue
        number = len(rows) + 1  # only desks that print are numbered
        # The one ledger owner for the minutes a reader sees: the estimate-time partition
        # of `edition.read`. `room` is a budget and `.printed` is the fitter's changing cost;
        # neither may reach the cover's index (owner decision 26).
        key = f"desk.{desk.desk_id}.read"
        minutes = plan.ledger.numbers.get(key)
        shown = minutes.display() if minutes is not None else ""
        words = {
            "index.number": str(number),
            "index.name": desk.name,
            "index.page": f"page {page}",
            "index.minutes": shown,
        }
        block = "cover-index-row" if shown else "cover-index-row-bare"
        rows.append(
            render(style, block, words, frame.content_px, cuts, type_scale=frame.type_scale)
        )
    return rows


def why_line(
    style: Style, plan: EditorialPlan, cuts: Mapping[str, Cut], frame: Frame
) -> list[Part]:
    """One line from the art direction's stated reason, never from an invented mood.

    The style owns the sentence for each reason code; `params` fills its slots. A code
    with no sentence prints nothing rather than leaking a raw key to the reader.
    """
    words = _why_words(style, plan)
    if not words:
        return []
    return render(
        style,
        "cover-why-line",
        {**cover_words(style, plan), "cover.why": words},
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )


def _why_words(style: Style, plan: EditorialPlan) -> str:
    """The style's reader-facing sentence for the cover's own move.

    The poster and the accent decide how the cover looks; a breather or a quote may be on
    without a page to show, so neither is allowed to promise air the reader will not get.
    A measured `why` picks a more exact sentence from the same label table.
    """
    by_code = {move.code: move for move in plan.art.moves}
    move = by_code.get("poster_cover") or by_code.get("day_accent")
    if move is None:
        move = next(iter(plan.art.moves), None)
    if move is None:
        return ""
    code = move.reason.code
    why = move.reason.params.get("why")
    sentence = style.labels.get(f"cover.why.{code}.{why}") or style.labels.get(f"cover.why.{code}")
    if not sentence:
        return ""
    for key, value in move.reason.params.items():
        sentence = sentence.replace("{" + key + "}", str(value))
    if "{" in sentence or "}" in sentence:
        return ""
    return sentence
