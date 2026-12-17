"""The style-stated page-fact reader: one critic key for any declared axis.

A candidate is judged on the composed plan, never on the declaration that produced it.
`AxisSpec.checks` names closed page facts; this module resolves them, reuses the route
predicate's operators, and states a failure as a structured reason. A new department adds
style rows; a new fact kind needs a capability, not a branch per department.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import get_args

from app.curated.contracts.common import JsonScalar, Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_route import passes_predicate
from app.curated.contracts.judge_axis import CheckPath, CheckPredicate
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import AxisSpec, Style

from .piece import blocks_of
from .reading import printed
from .rhythm import DOMINANCE

CHECK_VOCABULARY = frozenset(get_args(CheckPath))
#: Owner reviews named these as checks to study. They are candidates only: no style row
#: enables them here, and no balance verdict gates a paper until an owner ruling says so.
CANDIDATE_CHECKS = ("active_space", "balance", "type_on_art")


def _lead_id(plan: PagePlan) -> str | None:
    return next(
        (
            str(one.params["item"])
            for one in plan.findings
            if one.code == "editor.lead_eligible" and one.params.get("item")
        ),
        None,
    )


def _resolve(plan: PagePlan, path: CheckPath) -> object:
    """Resolve one closed page fact from what the reader will draw."""
    pages = plan.pages
    if path == "lead.stated":
        lead = _lead_id(plan)
        return lead is not None and any(
            one.code == "editor.lead_eligible" and one.params.get("item") == lead
            for one in plan.findings
        )
    if path == "lead.dominant":
        lead = _lead_id(plan)
        if lead is None:
            return False
        for page in pages:
            ranked = sorted(blocks_of(page), key=lambda one: one.area_px, reverse=True)
            if len(ranked) < 2:
                continue
            if ranked[0].item_id == lead and ranked[0].area_px >= DOMINANCE * ranked[1].area_px:
                return True
        return False
    if path == "lead.not_repeated":
        # The lead is not printed twice: one story, one print. The plan's own print record
        # (`critic.reading.printed`) says how an item prints — its page's features, a row, a
        # pairing line, an ALSO line — so a title, a deck or a note that merely *names* the
        # lead is not a second print. This check counted naming until 7 Dec 2026 (`TITLE_ROLES`
        # primitives naming the lead): on one real page that was the cover's title, the rail's
        # note heading and the lead's own headline, three "prints" of one story. A lead printed
        # as a feature *and* as a row still states two groups and still fails.
        lead = _lead_id(plan)
        if lead is None:
            return False
        mark = printed(plan).get(lead)
        return mark is None or len(mark.groups) <= 1
    if path == "page.owns_one_feature":
        return any(
            len({one.item_id for one in blocks_of(page) if one.item_id}) == 1 for page in pages
        )
    pictures = [one for page in pages for one in page.primitives if one.type == "picture"]
    if path == "picture.focus_known":
        return bool(pictures) and all(one.picture_item_id is not None for one in pictures)
    if path == "picture.whole_frame":
        return bool(pictures) and all(
            one.picture_scale is None or (one.picture_scale.factor or 1.0) <= 1.0
            for one in pictures
        )
    if path == "picture.native_aspect":

        def native(one):
            scale = one.picture_scale
            if scale is None or scale.native_px is None:
                return None
            return scale.native_px[0] / scale.native_px[1]

        stated = [one for one in pictures if native(one) is not None]
        return bool(stated) and all(
            abs(one.w_px / one.h_px - (native(one) or 0)) < 0.02 for one in stated
        )
    if path == "form.mark":
        return tuple(
            str(one.form.kicker or one.form.plane or "mark")
            for page in pages
            for one in page.primitives
            if one.form is not None
        )
    if path == "form.effect":
        return tuple(
            code
            for page in pages
            for one in page.primitives
            if one.form is not None
            for code in one.form.effects
        )
    raise ValueError(f"an undeclared page fact reached the checks reader: {path!r}")


def _passes(predicate: CheckPredicate, value: object) -> bool:
    """Presence on a boolean page fact means the fact is true, not merely stated."""
    if isinstance(value, bool) and predicate.op in ("present", "absent"):
        return value if predicate.op == "present" else not value
    return passes_predicate(predicate, value)


def _observed(value: object) -> JsonScalar:
    if isinstance(value, bool):
        return value
    if isinstance(value, (str, int, float)):
        return value
    return ",".join(str(one) for one in value) if isinstance(value, tuple) else str(value)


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

    def colophon_findings(self, plan: PagePlan) -> tuple[Reason, ...]:
        """The critic findings the colophon's reason counts can read, and nothing more.

        `colophon_facts._reasons` counts only findings whose code carries a
        `colophon.reason.<code>` label and whose `params.item` is a printed story; the art
        rules that can state such a code are `critic.art.COLOPHON_RULES`. A settled pass
        that draws the colophon for its numbers pays only them; the paper the reader gets
        still carries every finding of `axis_findings`.
        """
        if self.style is None or self.editorial is None or self.facts is None:
            return ()
        from .art import colophon_reasons

        return colophon_reasons(plan, self.editorial, self.facts, self.style)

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
