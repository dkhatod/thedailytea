"""The critic: an outside judge of a page plan, and the cost of what it finds.

The critic reads a `PagePlan` and the style that composed it, and states structured
findings (`rules.py`), so a bad page is data before anything is drawn. `badness.py` turns
those findings and the page's recorded slack into one number, per page and per edition;
`report.py` says what the number is made of, by rule and by page.

It never imports `flow`. The composer is what the critic judges, so the composer can never
be what explains the judge.
"""

from __future__ import annotations

from .badness import (
    PROVISIONAL_WEIGHTS,
    badness,
    finding_cost,
    fit_cost,
    page_badness,
    weights_for,
    with_badness,
)
from .report import Report, as_dict, build, critique, format_report
from .rules import RULES, Context, RuleRow, check, rule_of

__all__ = [
    "PROVISIONAL_WEIGHTS",
    "RULES",
    "Context",
    "Report",
    "RuleRow",
    "as_dict",
    "badness",
    "build",
    "check",
    "critique",
    "finding_cost",
    "fit_cost",
    "format_report",
    "page_badness",
    "rule_of",
    "weights_for",
    "with_badness",
]
