"""The critic report's printed sentences, split from `report.py`.

`report.py` shapes the report; this module is what a lane posts when it hands the critic
over (`format_report`) and the rule order it lists them in.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from .rules import RULES

if TYPE_CHECKING:
    from .report import Report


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
