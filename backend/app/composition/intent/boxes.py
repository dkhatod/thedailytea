"""A page taller than its box: the plan's own number, and the render's.

One sentence with two readers, so they sit together (TASK-DK0321 review; AGENTS.md rule 4). The
**plan** states `overflow_px` for every page it places and must never ship one: `refuse_overfull`
raises, and the build stops with the page, its role and the number in the message. The **render**
reports the height it actually drew, which the plan cannot prove about itself: `page_box_findings`
names the page, both numbers and the scroll height.

They are one rule because they are the same sentence — *this page is taller than its room* — asked
of the two facts that can answer it. When the plan's number is zero and the render still overflows,
the drawing is the author, not the composition.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from app.composition.intent.terms import Finding

#: A page may exceed its box by this much and still be the same page: the browser's last fraction
#: of a pixel is rounding. The plan's own number uses the same tolerance, so a page refused here is
#: a page the render would also call over.
PAGE_FIT_TOLERANCE_PX: Final[float] = 2.0


class OverfullPlan(ValueError):
    """A plan some page of which already says it is taller than its room.

    Refused rather than reported: a field that records a defect nobody reads is how
    `overflow_px > 0` survived five rounds of a report saying "no page over". The plan is the only
    author of this number, so the plan is where it must be impossible.
    """


def refuse_overfull(plan: Any) -> None:
    """Raise when any page states `overflow_px > 0`, naming the page and the number."""
    for page in plan.get("pages") or ():
        over = float(page.get("overflow_px") or 0.0)
        if over <= PAGE_FIT_TOLERANCE_PX:
            continue
        raise OverfullPlan(
            f"page {page.get('number')} ({page.get('role')}) states overflow_px {round(over, 1)}: "
            f"a page taller than its room is not a plan"
        )


def page_box_findings(plan: Mapping[str, Any], drawn: Mapping[str, Any]) -> list[Finding]:
    """Every rendered page taller than the page box the plan states.

    This is the check that would have caught 1502 against 1123 on the first day. The plan
    declares a page box; the browser reports the height it drew; the difference is the
    verdict, and it names the page and both numbers. The plan cannot prove its own height —
    only the render can.
    """
    box_px = float((plan.get("geometry") or {}).get("page_h") or 0.0)
    findings: list[Finding] = []
    for index, page in enumerate(drawn.get("pages") or ()):
        height = page.get("height")
        if height is None or not box_px:
            continue
        over = float(height) - box_px
        if over <= PAGE_FIT_TOLERANCE_PX:
            continue
        findings.append(
            Finding(
                "page.over-box",
                {
                    "page": page.get("number") or index + 1,
                    "role": page.get("role"),
                    "rendered_px": round(float(height), 1),
                    "box_px": round(box_px, 1),
                    "over_px": round(over, 1),
                    "scroll_px": page.get("scroll_height"),
                },
            )
        )
    return findings


#: A drawn box may differ from its declared box by this much and still be the same box:
#: sub-pixel rounding of a scaled image, never a second decision about its height.
PICTURE_BOX_TOLERANCE_PX: Final[float] = 2.0
