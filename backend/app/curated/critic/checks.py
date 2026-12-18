"""The style-stated page-fact reader: one critic key for any declared axis.

A candidate is judged on the composed plan, never on the declaration that produced it.
`AxisSpec.checks` names closed page facts; this module resolves them, reuses the route
predicate's operators, and states a failure as a structured reason. A new department adds
style rows; a new fact kind needs a capability, not a branch per department.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import get_args

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.judge_axis import CheckPath, CheckPredicate
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import AxisSpec, Style

from .check_facts import _observed, _passes, _resolve

CHECK_VOCABULARY = frozenset(get_args(CheckPath))
#: Owner reviews named these as checks to study. They are candidates only: no style row
#: enables them here, and no balance verdict gates a paper until an owner ruling says so.
CANDIDATE_CHECKS = ("active_space", "balance", "type_on_art")


def findings(plan: PagePlan, rows: Sequence[tuple[AxisSpec, CheckPredicate]]) -> tuple[Reason, ...]:
    """Failures on this plan, named by axis and check for the reader's reason sentence."""
    return tuple(
        Reason(
            kind="critic",
            code="critic.check_failed",
            params={
                "axis": axis.name,
                "check": predicate.path,
                "observed": _observed(_resolve(plan, predicate.path)),
            },
        )
        for axis, predicate in rows
        if axis.reader == "checks" and not _passes(predicate, _resolve(plan, predicate.path))
    )


def score(plan: PagePlan, predicates: Sequence[CheckPredicate]) -> float:
    """The share of declared checks the composed plan passes; an empty set passes."""
    if not predicates:
        return 1.0
    passed = sum(_passes(predicate, _resolve(plan, predicate.path)) for predicate in predicates)
    return passed / len(predicates)


class Judge:
    """The one judge, with the style's axes bound: rank plus its check findings.

    The judge is also where the art law reaches the paper: when it is handed the three
    documents the critic may read (`style`, `editorial`, `facts`), `axis_findings` adds every
    art-direction finding, so the composer's one carrier (C2, `flow/book.py`) writes them onto
    the plan beside the composer's own reasons. The review page and the colophon then read
    them without knowing the judge exists (ORDER.md Layer 2).
    """

    def __init__(
        self,
        axes: Sequence[AxisSpec],
        *,
        style: Style | None = None,
        editorial: EditorialPlan | None = None,
        facts: Mapping[str, ItemFacts] | None = None,
    ) -> None:
        self.axes = tuple(axes)
        self.style = style
        self.editorial = editorial
        self.facts = facts

    def __call__(self, plan: PagePlan, frame: object) -> tuple[float, ...]:
        from . import rhythm

        return rhythm.score(plan, frame, extra=self.axes)  # type: ignore[arg-type]

    def axis_findings(self, plan: PagePlan, frame: object | None = None) -> tuple[Reason, ...]:
        del frame
        stated = findings(
            plan,
            tuple((axis, one) for axis in self.axes for one in axis.checks),
        )
        return (*stated, *self.art_findings(plan))

    def art_findings(self, plan: PagePlan) -> tuple[Reason, ...]:
        """Every art-direction finding about this paper, or none when the judge lacks its inputs.

        A judge built with axes only (`Judge(style.judge_axes)`) states the checks and nothing
        more: the art rules read measured picture facts and a style, and a judge without them
        would report every picture as unmeasured.
        """
        if self.style is None or self.editorial is None or self.facts is None:
            return ()
        from .art import reasons

        return reasons(plan, self.editorial, self.facts, self.style)

    def cast_pages(self, plan: PagePlan, frame: object | None = None) -> tuple[int, ...]:
        """The crown trigger stays on the judge the flow already asks for it."""
        from . import rhythm

        return rhythm.cast_pages(plan, frame)  # type: ignore[arg-type]

    def badness(self, plan: PagePlan) -> float | None:
        """The critic's cost of this plan, for the settle guard (`flow.compose_settle`).

        A judge built without the three documents cannot price a plan and says so; the
        settle guard is then inert. The rank never reads this: `__call__` is the rank.
        """
        if self.style is None or self.editorial is None or self.facts is None:
            return None
        from .report import critique

        return critique(plan, self.editorial, self.facts, self.style).badness
