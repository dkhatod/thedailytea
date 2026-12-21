"""The stated readings: what the critic reports and never charges.

The editorial-quality scout's Adopt-now list adds readings that describe a page rather than
fail it. They are `Reason`s with a row in `words.json`, carried in `Report.stated` and
never in `Report.findings` or `badness` — the walk's rank and the critic's cost stay what
they were (`docs/art-direction.md`, the quality rubric).

- `measure_off` (in `rules/text.py`) reads the printed measure against the style's range;
- `variety_distance` reads `critic/variety.py` against the previous edition;
- `axis_score` records a blinded judge's 0-5 mark on one of the eight quality axes.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style

from . import variety
from .rules import text as text_rules
from .rules.rule_finding import Context

#: The eight reviewable axes, in the rubric's own order (`docs/art-direction.md`).
AXES: tuple[str, ...] = (
    "truth_completeness",
    "fit_to_story",
    "hierarchy_entry",
    "legibility_comfort",
    "balance_space",
    "variety_rhythm",
    "restraint_house_hand",
    "surprise_picture_fit",
)

#: The anchors a score runs between: 0 is the pole stated at the bad end, 5 the good end.
AXIS_SCORE_RANGE: tuple[float, float] = (0, 5)

#: Who may mark an axis. The critic never marks its own: a machine reading is a reading,
#: not a score, and a score comes from a person or a blind judge.
AXIS_SOURCES: tuple[str, ...] = ("human", "vlm", "owner")


def axis_score(axis: str, score: int | float, source: str) -> Reason:
    """One blinded judge's 0-5 score on one quality axis, as a structured reason."""
    if axis not in AXES:
        raise ValueError(f"unknown quality axis {axis!r}: expected one of {AXES}")
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        raise ValueError(f"an axis score is a number 0..5, not {score!r}")
    low, high = AXIS_SCORE_RANGE
    if not low <= float(score) <= high:
        raise ValueError(f"an axis score is between {low} and {high}, not {score!r}")
    if source not in AXIS_SOURCES:
        raise ValueError(f"an axis score source is one of {AXIS_SOURCES}, not {source!r}")
    value: int | float = int(score) if isinstance(score, int) else round(float(score), 2)
    return Reason(
        kind="critic",
        code="critic.axis_score",
        params={"axis": axis, "score": value, "source": source},
    )


def variety_reason(previous: PagePlan, plan: PagePlan) -> Reason:
    """How far this edition stands from the previous one, as a stated reason.

    The variety module measures; this states it with the parts as a readable list because
    a reason's params are scalars, never a nested object.
    """
    one, two = variety.signature(previous), variety.signature(plan)
    moved = variety.parts(one, two)
    return Reason(
        kind="critic",
        code="critic.variety_distance",
        params={
            "distance": round(variety.distance(one, two), 3),
            "parts": ",".join(f"{name}={value:.2f}" for name, value in moved.items()),
        },
    )


def stated(
    plan: PagePlan,
    editorial: EditorialPlan,
    facts: Iterable[ItemFacts],
    style: Style,
    *,
    previous: PagePlan | None = None,
    axis_scores: Sequence[Any] = (),
) -> tuple[Reason, ...]:
    """Every stated reading for one plan, in a stable order: measure, variety, scores."""
    facts_by_id = {one.item_id: one for one in facts}
    reasons = [
        row.finding
        for row in text_rules.measure_off(Context.of(plan, editorial, facts_by_id, style))
    ]
    if previous is not None:
        reasons.append(variety_reason(previous, plan))
    for entry in axis_scores:
        if isinstance(entry, Reason):
            if entry.code != "critic.axis_score":
                raise ValueError(f"not an axis score reason: {entry.code!r}")
            reasons.append(entry)
            continue
        axis, score, source = entry
        reasons.append(axis_score(str(axis), score, str(source)))
    return tuple(reasons)
