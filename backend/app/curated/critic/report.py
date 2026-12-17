"""What the critic found, in one shape: counts by rule, cost by page, and the total.

A finding is data (`rules.py`) and its cost is a number (`badness.py`); a person still has
to read the result, and step 3 has to compare two editions. This module is the one place
that shapes both: `build` tallies a run, `as_dict` is what a caller stores or compares,
and `format_report` is what a lane posts when it hands the critic over.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style

from . import readings
from .badness import badness, page_badness, weights_for
from .rules import RULES, RuleRow, check


@dataclass(frozen=True)
class Report:
    """One edition's critic run: what failed, where, and what it cost."""

    edition_id: str
    pages: int
    badness: float
    by_rule: dict[str, int] = field(default_factory=dict)
    by_page: dict[int, float] = field(default_factory=dict)
    findings: tuple[RuleRow, ...] = ()
    #: Stated readings (measure, variety, axis scores): reported, never charged.
    stated: tuple[Reason, ...] = ()

    @property
    def total(self) -> int:
        """How many findings, all rules together."""
        return len(self.findings)

    @property
    def rules_failed(self) -> list[str]:
        """Which rules failed, in the reference judge's order."""
        return [rule for rule in _order(self.by_rule) if self.by_rule[rule]]

    @property
    def worst_page(self) -> int | None:
        """The page that costs the most, or `None` for an edition with no pages."""
        return max(self.by_page, key=lambda page: self.by_page[page]) if self.by_page else None


def build(
    plan: PagePlan,
    rows: Iterable[RuleRow],
    *,
    weights: Mapping[str, int] | None = None,
    style: Style | None = None,
    scale_step: float | None = None,
    stated: Iterable[Reason] = (),
) -> Report:
    """Tally a run: one finding list in, one edition's report out."""
    found = list(rows)
    costs = dict(weights) if weights is not None else weights_for(style)
    by_rule: dict[str, int] = {}
    for row in found:
        by_rule[row.rule] = by_rule.get(row.rule, 0) + 1
    by_page = {page.n: page_badness(page, found, costs) for page in plan.pages}
    return Report(
        edition_id=plan.edition_id,
        pages=len(plan.pages),
        badness=badness(found, costs, plan, scale_step=scale_step),
        by_rule=by_rule,
        by_page=by_page,
        findings=tuple(found),
        stated=tuple(stated),
    )


def critique(
    plan: PagePlan,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    *,
    weights: Mapping[str, int] | None = None,
    scale_step: float | None = None,
    previous: PagePlan | None = None,
    axis_scores: Sequence[Any] = (),
) -> Report:
    """Judge a plan, tally it, and state the readings that never fail.

    `previous` is the earlier edition the variety distance is measured against;
    `axis_scores` are `(axis, score, source)` tuples or `readings.axis_score` reasons.
    Neither changes the findings or the badness.
    """
    rows = check(plan, editorial, facts, style)
    stated = readings.stated(
        plan, editorial, facts.values(), style, previous=previous, axis_scores=axis_scores
    )
    return build(plan, rows, weights=weights, style=style, scale_step=scale_step, stated=stated)


def as_dict(report: Report) -> dict[str, Any]:
    """The report as plain data: comparable, storable, and safe to print."""
    return {
        "edition_id": report.edition_id,
        "pages": report.pages,
        "badness": round(report.badness, 3),
        "findings": report.total,
        "by_rule": dict(sorted(report.by_rule.items())),
        "by_page": {str(page): round(cost, 3) for page, cost in sorted(report.by_page.items())},
        "worst_page": report.worst_page,
        "stated": [
            {"kind": one.kind, "code": one.code, "params": dict(one.params)}
            for one in report.stated
        ],
    }


def format_report(report: Report) -> str:
    """The report as a few lines a lane can post: the total, then each rule that failed."""
    lines = [
        f"{report.edition_id}: {report.total} finding(s) over {report.pages} page(s), "
        f"badness {report.badness:.1f}"
    ]
    for rule in report.rules_failed:
        pages = sorted({row.page for row in report.findings if row.rule == rule and row.page})
        where = _pages(pages)
        lines.append(f"  {rule}: {report.by_rule[rule]}{where}")
    if report.stated:
        lines.append("  stated:")
        counts: dict[str, int] = {}
        for one in report.stated:
            counts[one.code] = counts.get(one.code, 0) + 1
        for code in sorted(counts):
            lines.append(f"    {code}: {counts[code]}")
    return "\n".join(lines)


def _pages(pages: list[int]) -> str:
    """Where a rule failed, in words a reader can use: one page, or the ends of a span."""
    if not pages:
        return ""
    if len(pages) == 1:
        return f" (page {pages[0]})"
    return f" (pages {pages[0]}..{pages[-1]})"


def _order(by_rule: Mapping[str, int]) -> list[str]:
    """The rules in the order the critic runs them, so two reports list them alike."""
    known = [rule for rule in RULES if rule in by_rule]
    return known + [rule for rule in by_rule if rule not in RULES]
