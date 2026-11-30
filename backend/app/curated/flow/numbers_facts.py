"""Read-only rows for the closing Numbers page.

This module reads the settled ledger, the frame's flatplan and the paper's reasons. It
computes no new number and owns no visual page: the Numbers art lane draws these rows.
Every row names the key or reason that authorises it, so a figure cannot float free of its
source (`docs/adr/0088-amendment-10-the-edited-paper.md`).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style

SCORE_REASON_CODES = frozenset(
    {
        "layout.score_inactive",
        "layout.score_order",
        "layout.score_turn",
        "layout.score_loudness",
        "layout.score_loudness_unmeasured",
        "art.score_hue",
        "art.score_hue_refused",
        "critic.score_binding",
        "critic.score_binding_mismatch",
    }
)


@dataclass(frozen=True)
class FactRow:
    """One figure or count, with the key or reason that binds it."""

    key: str
    value: float | int | str
    bound: bool


@dataclass(frozen=True)
class NumbersFacts:
    """The four ledgers the closing page may print, in one typed record."""

    contour: tuple[FactRow, ...] = ()
    alcove: tuple[FactRow, ...] = ()
    turns: tuple[FactRow, ...] = ()
    reasons: tuple[FactRow, ...] = ()
    minutes: tuple[FactRow, ...] = ()


def numbers_facts(
    style: Style,
    page: PagePlan,
    editorial: EditorialPlan,
    *,
    printed: bool,
) -> NumbersFacts:
    """Read the Score and the ledger from one composed frame; never recompose."""
    score = page.score
    if score is None:
        return NumbersFacts()
    stated = {one.code for one in [*page.findings, *score.reasons]}
    contour = tuple(
        FactRow(
            key=f"score.{source}.{field}",
            value=value,
            bound=source in stated or "layout.score_loudness" in stated,
        )
        for source, reading, authority in (
            ("predicted", score.predicted, "layout.score_loudness"),
            ("measured", score.measured, "critic.score_binding"),
        )
        if reading is not None
        for field, value in (
            ("peaks", reading.peaks),
            ("repeats", reading.repeats),
            ("flatness", round(reading.flatness, 4)),
            ("cost", round(reading.cost, 4)),
        )
        if authority in stated
    )
    alcove = (
        FactRow("score.alcove.item", score.alcove.item_id, score.alcove.item_id == editorial.lead),
        FactRow(
            "score.alcove.score",
            round(score.alcove.worth * score.alcove.art_capacity, 4),
            score.alcove.reason.code in stated,
        ),
    )
    turns = tuple(
        FactRow(f"score.turn.{turn.id}", turn.delta, turn.reason.code in stated)
        for turn in score.turns
    )
    counts: dict[str, int] = {}
    for reason in [
        *page.findings,
        *(reason for feature in editorial.features for reason in feature.reasons),
    ]:
        counts[reason.code] = counts.get(reason.code, 0) + 1
    reason_rows = tuple(
        FactRow(f"reasons.{code}", count, code in style.reason_text)
        for code, count in sorted(counts.items())
        if code in SCORE_REASON_CODES or code in style.reason_text
    )
    minutes: tuple[FactRow, ...] = ()
    if printed and page.ledger is not None:
        minutes = tuple(
            FactRow(key, number.value, True)
            for key, number in page.ledger.numbers.items()
            if key.endswith(".printed")
        )
    return NumbersFacts(contour, alcove, turns, reason_rows, minutes)
