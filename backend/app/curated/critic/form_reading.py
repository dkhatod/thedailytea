"""The form reading: do the stamps on the drawn plan agree with themselves?

`flow.compile_form_marks` stamps five decisions on primitives the reader already draws. The composer
cannot judge its own form, so this module reads the marks after composition: one monumental
per route, at most one crossing, a stated fill or its fallback, and a kicker. A plan with no
marks is neutral — the reading has no form to judge. Failures are structured reasons, not
prose; the style owns their sentences.
"""

from __future__ import annotations

from collections import defaultdict

from app.curated.contracts.common import Reason
from app.curated.contracts.form_marks import FormMarks
from app.curated.contracts.page_plan import PagePlan

from .rules.rule_finding import RuleRow

CHECKS = 4


def _marks_of(plan: PagePlan) -> dict[str, tuple[FormMarks, ...]]:
    """Every stamp on the plan, grouped by the route that decided it."""
    found: dict[str, list[FormMarks]] = defaultdict(list)
    for page in plan.pages:
        for primitive in page.primitives:
            if primitive.form is not None:
                found[primitive.form.route_id].append(primitive.form)
    return {route: tuple(marks) for route, marks in found.items()}


def findings(plan: PagePlan) -> tuple[RuleRow, ...]:
    """The checks that failed, one row per route and rule."""
    rows: list[RuleRow] = []
    for route, marks in sorted(_marks_of(plan).items()):
        counts = {
            "monumental": sum(1 for one in marks if one.monumental),
            "cross": sum(1 for one in marks if one.cross),
            "fill": sum(
                1 for one in marks if one.fill_src is not None or one.fill_fallback is not None
            ),
            "kicker": sum(1 for one in marks if one.kicker is not None),
        }
        bad: tuple[tuple[str, bool, dict[str, str | int]], ...] = (
            (
                "form_monumental",
                counts["monumental"] != 1,
                {"route": route, "count": counts["monumental"]},
            ),
            ("form_crossing", counts["cross"] > 1, {"route": route, "count": counts["cross"]}),
            ("form_fill", counts["fill"] == 0, {"route": route, "count": counts["fill"]}),
            ("form_kicker", counts["kicker"] == 0, {"route": route, "count": counts["kicker"]}),
        )
        for code, failed, params in bad:
            if failed:
                rows.append(RuleRow(finding=Reason(kind="critic", code=code, params=params)))
    return tuple(rows)


def score(plan: PagePlan) -> float:
    """The share of form checks that passed; `1.0` when the paper carries no form."""
    routes = _marks_of(plan)
    if not routes:
        return 1.0
    total = CHECKS * len(routes)
    return (total - len(findings(plan))) / total
