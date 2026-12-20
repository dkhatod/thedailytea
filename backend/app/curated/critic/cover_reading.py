"""The cover reading: did the composer state the cover, and does the cover agree?

The cover is exempt from rhythm's body-spread checks (`rhythm._split`); its air is drawn.
This reading measures cover facts instead: the layout and lead were stated as structured
reasons, one lead block owns the cover by `rhythm.DOMINANCE`, and a cover still is not
printed again in the body. A plan with no cover page is neutral.
"""

from __future__ import annotations

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import Page, PagePlan
from app.curated.contracts.style import Frame

from .piece import blocks_of
from .rhythm import DOMINANCE
from .rules.rule_finding import RuleRow

LAYOUT_CODE = "layout.cover_admissible"
LEAD_CODE = "editor.lead_eligible"


def _cover(plan: PagePlan) -> Page | None:
    return next((page for page in plan.pages if page.role == "cover"), None)


def _stated(plan: PagePlan) -> tuple[str, str]:
    """The stated layout and lead, each empty when the composer did not say."""
    layout = next(
        (one.params.get("name") for one in plan.findings if one.code == LAYOUT_CODE), None
    )
    lead = next((one.params.get("item") for one in plan.findings if one.code == LEAD_CODE), None)
    return (
        str(layout) if isinstance(layout, str) else "",
        str(lead) if isinstance(lead, str) else "",
    )


def findings(plan: PagePlan) -> tuple[RuleRow, ...]:
    """The cover checks that failed, as structured reasons."""
    cover = _cover(plan)
    if cover is None:
        return ()
    layout, lead = _stated(plan)
    rows: list[RuleRow] = []
    named_lead = any(primitive.item_id is not None for primitive in cover.primitives)
    if not layout or (not lead and named_lead):
        rows.append(
            RuleRow(
                finding=Reason(
                    kind="critic",
                    code="cover_chosen",
                    params={"name": layout, "lead": lead},
                )
            )
        )
    if lead:
        blocks = blocks_of(cover)
        chosen = next((one for one in blocks if one.item_id == lead), None)
        ranked = sorted(blocks, key=lambda one: one.area_px, reverse=True)
        ratio = (
            chosen.area_px / ranked[1].area_px
            if chosen is not None and len(ranked) > 1 and ranked[1].area_px
            else float(DOMINANCE)
            if chosen is not None
            else 0.0
        )
        if chosen is None or not ranked or chosen is not ranked[0] or ratio < DOMINANCE:
            rows.append(
                RuleRow(
                    finding=Reason(
                        kind="critic",
                        code="cover_lead",
                        params={"lead": lead, "share": round(ratio, 4)},
                    )
                )
            )
    cover_stills = {
        one.picture_item_id or one.item_id
        for page in plan.pages
        if page.role == "cover"
        for one in page.primitives
        if one.type == "picture" and (one.picture_item_id or one.item_id)
    }
    for page in plan.pages:
        if page.role != "body":
            continue
        for primitive in page.primitives:
            item = primitive.picture_item_id or primitive.item_id
            if item is not None and item in cover_stills:
                rows.append(
                    RuleRow(
                        finding=Reason(
                            kind="critic",
                            code="cover_unrepeat",
                            params={"item": item, "page": page.n},
                        )
                    )
                )
    return tuple(rows)


def score(plan: PagePlan, frame: Frame | None = None) -> float:
    """The share of cover checks that passed; `1.0` when the paper has no cover."""
    del frame  # a cover is measured from its plan, not from the body frame's boxes
    if _cover(plan) is None:
        return 1.0
    return (3 - len(findings(plan))) / 3
