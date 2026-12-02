"""The continuation rows a cut story is owed on the back page.

A story the paper printed in part did print: it is not a leftover, and it is not lost. More
names it once, as the story's continuation, and states `article.cut` with the minutes printed
and the minutes in full (rulings D128/D130; ADR-0117 counts that row as the item's continuation,
never as a second print).

This module owns the candidate and its reason. `more_entries` owns the page, the budget and the
choice, so the two questions — "what does a cut owe More?" and "what does More print?" — stay
apart. Every figure is read from the edition's ledger, the one record the tail's own line reads.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan, Ledger
from app.curated.contracts.style import Style

#: The More note a continuation row prints; the renderer reads `params["why"]`.
CUT_WHY = "cut"

#: The reason code a continuation row states. Words for it live in `words.json`.
CUT_CODE = "article.cut"

#: The desk formats that set a feature's body. `editor.desk_plan` states the same rule when it
#: prices the paper ("only a lead or a feature desk sets the article's body"); this module reads
#: it to name only the stories whose body the paper really poured, so a story that prints as a
#: brief row is never called a cut (the invariant `tests/test_curated_more_cuts.py` pins it).
BODY_FORMATS = ("feature",)


@dataclass(frozen=True)
class CutRow:
    """One story's continuation: the item, the desk that printed it, and its two figures."""

    item_id: str
    desk_id: str
    rank: int
    printed_min: float
    total_min: float

    @property
    def why(self) -> str:
        return CUT_WHY


def rows(
    plan: EditorialPlan, ledger: Ledger | None, style: Style | None = None
) -> tuple[CutRow, ...]:
    """Every story the paper cut, in the plan's own feature order.

    A `full` cut prints whole and owes More nothing. A story that prints as a brief row was not
    cut: its body never poured, so it is not named here. A cut with no ledger figure (an older
    plan, or a frame that printed no body) states no minutes, so it is not named either: More
    never invents a figure the edition did not print.
    """
    if ledger is None:
        return ()
    found: list[CutRow] = []
    for feature in plan.features:
        cut = feature.cut
        if cut is None or cut.kind != "at_break":
            continue
        desk = _desk(plan, feature.item_id)
        if not _pours_body(plan, style, feature.item_id, desk):
            continue
        figures = _figures(ledger, feature.item_id)
        if figures is None:
            continue
        found.append(CutRow(feature.item_id, desk, len(found), *figures))
    return tuple(found)


def _pours_body(plan: EditorialPlan, style: Style | None, item_id: str, desk_id: str) -> bool:
    """Whether the paper pours this story's cut body: the lead, or a body-format desk.

    A style this engine has no rows for (an older plan, a probe) answers yes: the ledger figure
    is then the only test, which is what the frame would have printed.
    """
    if item_id == plan.lead:
        return True
    row = style.desk_row(desk_id) if style is not None else None
    if row is None:
        return True
    return row.format in BODY_FORMATS


def by_item(rows_: tuple[CutRow, ...]) -> Mapping[str, CutRow]:
    """The continuation of each cut story, keyed by item, for the row that names it."""
    return {row.item_id: row for row in rows_}


def reason(row: CutRow) -> Reason:
    """The structured reason a continuation row states: minutes printed and minutes in full."""
    return Reason(
        kind="editor",
        code=CUT_CODE,
        params={
            "item": row.item_id,
            "desk": row.desk_id,
            "printed_min": row.printed_min,
            "total_min": row.total_min,
            "why": row.why,
        },
    )


def _figures(ledger: Ledger, item_id: str) -> tuple[float, float] | None:
    """The two keyed figures one cut stated, from the ledger's own keys (never parsed prose)."""
    prefix = f"item.{item_id}.cut."
    printed: float | None = None
    total: float | None = None
    for key, number in ledger.numbers.items():
        if not key.startswith(prefix):
            continue
        if key.endswith(".printed"):
            printed = number.value
        elif key.endswith(".total"):
            total = number.value
    if printed is None or total is None:
        return None
    return printed, total


def _desk(plan: EditorialPlan, item_id: str) -> str:
    """The desk that printed the story: its routed desk, from the editor's own reason."""
    reason_ = plan.desk_reasons.get(item_id)
    return str(reason_.params.get("desk", "")) if reason_ is not None else ""
