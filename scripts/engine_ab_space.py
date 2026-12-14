"""Foot slack, interior air and the largest mid-column hole: the three numbers a page's fit needs.

The owner's ruling on set 11 (`docs/decisions.md`, "the pin is the step the ladder chose") was
about space: the pane that *prevented a large gap* won. The numbers behind it are a correction to
the instrument, not a taste note — on the page the owner judged the rejected pane had *smaller*
foot slack (1 px vs 12), 19 % more interior air (108 px vs 91) and a bigger hole mid-column
(36 px vs 19), so `slack_px` alone recommended the page nobody wanted.

So a comparison row states three things for each pane, and never slack alone:

- **foot** — the empty page left under the last flow box (`geometry.measured_slack`, the judge's
  own measure, so the row and the critic cannot disagree).
- **air** — the sum of the positive vertical gaps *inside* each column. The gap below a column's
  last box is the foot and is counted once, as `foot`; it is never air here.
- **hole** — the largest one of those gaps, with the two primitives it stands between, so the
  claim "a page left a hole" can name what opened and closed it instead of pointing at a number.

This module measures a plan; it composes, judges and draws nothing. It is the one owner of these
three numbers: the A/B index reads them here, and a lane that needs the same figures calls
`spaces()` rather than re-deriving geometry.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from typing import Any

from app.curated.contracts.page_plan import Page, PagePlan  # pyrefly: ignore[missing-import]
from app.curated.contracts.style import Frame  # pyrefly: ignore[missing-import]
from app.curated.critic.geometry import (  # pyrefly: ignore[missing-import]
    Box,
    boxes_of,
    column_index,
    column_spans,
    measured_slack,
)
from app.curated.styles import load_style  # pyrefly: ignore[missing-import]

#: The page's own furniture: it never counts as ink, and its box is not a column's content.
FURNITURE = ("folio", "masthead")

#: One frame lookup for the whole process: the style is read once, and a frame id that is not
#: in it is a caller error worth naming rather than a zero.
FRAMES = {frame.frame_id: frame for frame in load_style().frames}


@dataclass(frozen=True)
class Space:
    """How one page spends its room: the foot it leaves, the air inside, the largest hole."""

    foot_px: int
    air_px: int
    hole_px: int
    #: The two primitives the largest hole stands between, named for a reviewer. Empty when the
    #: page has no interior gap at all.
    between: tuple[str, str] = ("", "")

    def record(self) -> dict[str, Any]:
        return {
            "foot_px": self.foot_px,
            "air_px": self.air_px,
            "hole_px": self.hole_px,
            "between": list(self.between),
        }


def name_of(box: Box | None) -> str:
    """One primitive, in the words a reader can find on the page: type, role and first line."""
    if box is None or box.primitive is None:
        return "—"
    primitive = box.primitive
    words = ""
    if primitive.lines:
        words = primitive.lines[0].text[:30]
    elif primitive.initial_text:
        words = primitive.initial_text[:30]
    return f"{primitive.type}/{primitive.role}@{box.y} {words!r}"


def _ink(page: Page) -> list[Box]:
    """The page's boxes that print words or art, never its own furniture."""
    return [
        box
        for box in boxes_of(page)
        if box.primitive is None or box.primitive.role not in FURNITURE
    ]


def gaps(frame: Frame, page: Page) -> list[tuple[int, Box, Box]]:
    """Every positive vertical gap inside a column: (px, the box above, the box below).

    A box belongs to the first column it overlaps, so a head that spans the measure is counted
    once. The gap from a column's top to its first box is not air — a page's first line sits on
    the flow's top unless a picture opens it — so it is not counted either.
    """
    found: list[tuple[int, Box, Box]] = []
    for index in range(len(column_spans(frame))):
        boxes = sorted(
            (box for box in _ink(page) if column_index(frame, box) == index),
            key=lambda box: box.y,
        )
        for above, below in pairwise(boxes):
            if below.y > above.bottom:
                found.append((below.y - above.bottom, above, below))
    return found


def measure(frame: Frame, page: Page) -> Space:
    """The three numbers for one page, from the critic's geometry and the plan's own boxes."""
    inside = gaps(frame, page)
    widest = max(inside, key=lambda one: one[0], default=None)
    return Space(
        foot_px=measured_slack(frame, page),
        air_px=sum(one[0] for one in inside),
        hole_px=widest[0] if widest is not None else 0,
        between=(name_of(widest[1]), name_of(widest[2])) if widest is not None else ("", ""),
    )


def spaces(plan: dict[str, Any]) -> dict[int, Space]:
    """Every page's space, by page number, from one plan.

    A synthetic plan (the classifier's tests build those) has no frame, and asking it for space
    would be asking for a measurement that does not exist: the answer is `{}`, never a zero that
    reads as "a page with no air". A plan that *does* name a frame is validated strictly, so a
    malformed plan raises instead of quietly losing its columns.
    """
    if not isinstance(plan.get("frame_id"), str):
        return {}
    model = PagePlan.model_validate(plan)
    frame = FRAMES.get(model.frame_id)
    if frame is None:
        raise KeyError(f"engine_ab_space: no frame {model.frame_id!r} in the style")
    return {page.n: measure(frame, page) for page in model.pages}
