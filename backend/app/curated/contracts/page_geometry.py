"""The plan's page box and flow foot: one arithmetic shared by the composer and the judge.

The flow that records a page's foot and the critic that judges it read the same inset box and
the same flow foot. The folio prints in its own band and is never flow; a drawn box's
transform bounds are the rectangle the reader paints into (`contracts.page_plan.drawn_box`).
"""

from __future__ import annotations

from dataclasses import dataclass

from .page_plan import Page, Primitive, drawn_box
from .style import Frame

#: The name the style states each page role's content box under (page kit §2).
INSET_KEY = "insets"
#: The page the style calls the back cover while the plan still calls it a body page.
BACK_ROLE = "back-cover"
#: The role the plan gives the page foot's words.
FOLIO_ROLE = "folio"


@dataclass(frozen=True)
class Box:
    """A rectangle in page coordinates, and the primitive it came from, if any."""

    x: int
    y: int
    w: int
    h: int
    primitive: Primitive | None = None

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h

    def overlap_px(self, other: Box) -> tuple[int, int]:
        """How far two boxes overlap on each axis. Negative when they are apart."""
        return (
            min(self.right, other.right) - max(self.x, other.x),
            min(self.bottom, other.bottom) - max(self.y, other.y),
        )


def inset_of(frame: Frame, role: str, section: str = "") -> tuple[int, int]:
    """The page's content box as (top, foot), from the style's inset for its role.

    The plan names a back cover as `role="back-cover"`. A plan written before the role
    existed calls it a body page and names its section `end`, so that reads the back cover's
    box too. A role with no inset takes the frame's margins, which is a body page.
    """
    insets = getattr(frame, INSET_KEY, None) or {}
    inset = insets.get(BACK_ROLE if section == "end" else role) or insets.get("body")
    top = inset.top_px if inset is not None else frame.margin_top_px
    bottom = inset.bottom_px if inset is not None else frame.margin_bottom_px
    return int(top), int(frame.height_px - bottom)


def page_content(frame: Frame, page: Page) -> Box:
    """The area one page prints inside: the frame's margins, or its role's own inset.

    Page kit §2 puts the running head and the foot in the margins, so a page that prints
    neither may use them: the cover and the back cover print no running head, and the
    style states how much room each takes back. The plan carries no inset, so the style's
    frame does — the same data the pour reads, which keeps the judge and the composer
    looking at one number.
    """
    top, bottom = inset_of(frame, page.role, page.section)
    return Box(frame.margin_left_px, top, frame.content_px, bottom - top)


def flow_foot(frame: Frame) -> int:
    """Where the flow ends: the frame's bottom margin, above the folio's own band."""
    return frame.height_px - frame.margin_bottom_px


def measured_slack(frame: Frame, page: Page) -> int:
    """How much empty page is left at the flow's foot.

    The deepest non-folio drawn box, clipped to the flow's foot and measured from the page's
    own inset top. The folio prints in the foot's own band (§2), not in the flow; and the
    flow stops at the frame's bottom margin whatever the page's inset says.
    """
    top = page_content(frame, page).y
    foot = flow_foot(frame)
    boxes = [drawn_box(primitive) for primitive in page.primitives if primitive.role != FOLIO_ROLE]
    deepest = max((y + h for _x, y, _w, h in boxes), default=top)
    deepest = min(deepest, foot)
    return max(foot - deepest, 0)
