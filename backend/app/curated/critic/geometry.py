"""Where a page plan puts things: rectangles, the content area, holes, columns and feet.

A rule asks questions about geometry — how far outside the margin a box is, how large the
biggest empty rectangle is, how deep each column reaches, how much empty page is left at
the foot, which column a picture sits in. This module answers those, once each, so a rule
reads like the sentence in the page kit and not like an array scan.

Nothing here knows a rule, a style's limits or a finding. It is the plan's arithmetic, and
the constants that go with it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import NamedTuple, Protocol

from app.curated.contracts.page_plan import Page, Primitive, drawn_box
from app.curated.contracts.style import Frame


class Inked(Protocol):
    """Anything the plan prints at a box: a primitive, or the piece that holds some."""

    @property
    def y_px(self) -> float: ...

    @property
    def h_px(self) -> float: ...


def deepest_ink(parts: Sequence[Inked], default: int = 0) -> int:
    """The last pixel row a set of printed things inks: the deepest foot in the set.

    One author for "where does this ink end", because five rules ask it at five scopes -- a
    page, a cell, a piece, a band, the flow -- and the second copy is how one of them drifts
    (set 22's census). The scope stays the caller's: only the arithmetic is shared.
    """
    return int(max((one.y_px + one.h_px for one in parts), default=default))


class Hole(NamedTuple):
    """The rectangle page kit §8 calls a hole: wider than 160, taller than 120."""

    w: int
    h: int


#: Page kit §8: any other empty rectangle inside the content area is a defect.
HOLE_MAX = Hole(160, 120)

#: The sampling grid `check.mjs` measures a hole on, so a size here means the same as a
#: size there.
GRID_PX = 10

#: The printer's mark that closes an edition (page kit §7.6): "- 30 -", the sign a
#: finished paper prints under its last row. It is furniture, not content, and both the
#: band rule and the field rule read its words — stated here once because the flow's own
#: constant is the flow's, and the critic never imports the flow.
END_MARK = "- 30 -"


def is_mark(primitive: Primitive) -> bool:
    """Whether a primitive is the printer's mark, by its words (§7.6).

    The mark is furniture that carries no role of its own (the `foot` block sets it as a
    credit line), so the words are the one thing that names it.
    """
    return (
        primitive.type == "text"
        and bool(primitive.lines)
        and "".join(line.text for line in primitive.lines).strip() == END_MARK
    )


#: A browser's rounding, once. The plan is whole pixels, so a disagreement larger than
#: this is a real one.
TOLERANCE_PX = 2

#: How far outside the content area a box may still be called inside it (page kit §2).
OUTSIDE_PX = 1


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


def content_area(frame: Frame) -> Box:
    """The area everything must print inside: the frame less its margins (page kit §2)."""
    return Box(
        frame.margin_left_px,
        frame.margin_top_px,
        frame.content_px,
        frame.height_px - frame.margin_top_px - frame.margin_bottom_px,
    )


#: The name the style states each page role's content box under (page kit §2).
INSET_KEY = "insets"
#: The page the style calls the back cover while the plan still calls it a body page.
BACK_ROLE = "back-cover"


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


def furniture_area(frame: Frame) -> Box:
    """Where a page's own furniture may print: the content's width on the page's own height.
    Page kit §2 gives the page foot its own band ("nothing else may enter this band"), so the
    folio is not inside the content area, which is the flow's box. It still may not leave the
    page or the left and right margins, and this box is what says so.
    """
    return Box(frame.margin_left_px, 0, frame.content_px, frame.height_px)


#: Bounded identity memo: the critic asks one page for its boxes from many rules (the rhythm
#: judge, the art law, the badness tally). The page is immutable; the weak reference keeps no
#: page alive, and the list is copied out so a caller cannot reorder the cache.
_BOXES: dict[int, tuple[object, tuple[Box, ...]]] = {}
_BOXES_MAX = 4096


def boxes_of(page: Page) -> list[Box]:
    """One page's primitives, as the rectangles the reader paints into (transform bounds)."""
    hit = _BOXES.get(id(page))
    if hit is not None and hit[0]() is page:  # type: ignore[operator]
        return list(hit[1])
    boxes = tuple(Box(*drawn_box(p), p) for p in page.primitives)
    if len(_BOXES) >= _BOXES_MAX:
        _BOXES.clear()
    import weakref

    _BOXES[id(page)] = (weakref.ref(page), boxes)
    return list(boxes)


#: The pages that print a running head: a body page and the contents. The cover and the back
#: cover print none (page kit §7.6), so their own art may use the top of the page.
HEAD_ROLES = ("body", "contents")

#: The role the running head's words carry, and the page foot's.
HEAD_ROLE = "label"
FOLIO_ROLE = "folio"


def head_band(frame: Frame, page: Page) -> Box | None:
    """The running head's band: the top of the page's box down to the flow's first line.

    A page that prints no running head has no head band, because the band is the head's: the
    cover and the back cover start their content at the top of their own box (page kit §7.6).
    The band is the page's own inset's top down to the frame's margin, both the style's data.
    """
    if page.role not in HEAD_ROLES:
        return None
    top, _ = inset_of(frame, page.role, page.section)
    height = frame.margin_top_px - top
    if height <= 0:
        return None
    return Box(frame.margin_left_px, top, frame.content_px, height)


def folio_band(frame: Frame, page: Page) -> Box | None:
    """The page foot's band: the strip the page's folio prints in, across the content width.

    The band is read from the plan rather than from a constant, because the plan is what
    prints the folio: a page with none has no band to protect. Its width is
    `furniture_area`'s, so a line that runs into the foot is over the page number wherever
    on the line it stands.
    """
    boxes = [
        box
        for box in boxes_of(page)
        if box.primitive is not None and box.primitive.role == FOLIO_ROLE
    ]
    if not boxes:
        return None
    area = furniture_area(frame)
    top = min(box.y for box in boxes)
    bottom = max(box.bottom for box in boxes)
    return Box(area.x, top, area.w, bottom - top)


def largest_hole(boxes: list[Box], content: Box, floor: int) -> Box:
    """The largest empty rectangle inside `content`, above `floor`.

    `check.mjs`'s own scan, on a 10 px grid: the page is sampled, the filled cells are
    marked, and the largest all-empty rectangle is found row by row with a histogram. The
    grid is why a hole here is the same size as a hole there.
    """
    columns = max(1, content.w // GRID_PX)
    lines = max(1, (floor - content.y) // GRID_PX)
    filled = bytearray(columns * lines)
    for box in boxes:
        first_col = max(0, (box.x - content.x) // GRID_PX)
        last_col = min(columns, -((content.x - box.right) // GRID_PX))
        first_row = max(0, (box.y - content.y) // GRID_PX)
        last_row = min(lines, -((content.y - box.bottom) // GRID_PX))
        for row in range(first_row, last_row):
            base = row * columns
            for column in range(first_col, last_col):
                filled[base + column] = 1
    heights = [0] * columns
    best_w = best_h = 0
    best_x, best_y = content.x, content.y
    for row in range(lines):
        stack: list[int] = []
        base = row * columns
        for column in range(columns):
            heights[column] = 0 if filled[base + column] else heights[column] + 1
        for column in range(columns + 1):
            current = -1 if column == columns else heights[column]
            while stack and heights[stack[-1]] >= current:
                height = heights[stack.pop()]
                left = stack[-1] + 1 if stack else 0
                width = column - left
                if width * height > best_w * best_h:
                    best_w, best_h = width, height
                    best_x = content.x + left * GRID_PX
                    best_y = content.y + (row - height + 1) * GRID_PX
            if column < columns:
                stack.append(column)
    return Box(best_x, best_y, best_w * GRID_PX, best_h * GRID_PX)


def column_spans(frame: Frame) -> list[tuple[int, int]]:
    """Each column's left edge and width, in page coordinates."""
    spans: list[tuple[int, int]] = []
    left = frame.margin_left_px
    for width in frame.columns_px:
        spans.append((left, width))
        left += width + frame.gutter_px
    return spans


def column_bottoms(frame: Frame, page: Page) -> list[int]:
    """How deep each column of the page reaches.

    A primitive that spans two columns — a section's head — raises both, because it sits
    over both (page kit §7.2).
    """
    top = page_content(frame, page).y
    bottoms = [top] * len(frame.columns_px)
    for box in boxes_of(page):
        for index, (left, width) in enumerate(column_spans(frame)):
            if min(box.right, left + width) - max(box.x, left) > width * 0.5:
                bottoms[index] = max(bottoms[index], box.bottom)
    return bottoms


def column_index(frame: Frame, box: Box) -> int:
    """Which column a box starts in: the first one it overlaps at all.

    A page's columns share one vertical axis, so `y` alone cannot order two boxes: the
    second column starts at the top of the page again. Anything that reads a page in
    reading order needs this number beside `y`.
    """
    for index, (left, width) in enumerate(column_spans(frame)):
        if min(box.right, left + width) - max(box.x, left) > 0:
            return index
    return 0


def cell_px(frame: Frame, box: Box) -> int | None:
    """The column a picture sits in, or `None` when it is a head's picture (page kit §5a)."""
    for left, width in column_spans(frame):
        if box.x >= left - TOLERANCE_PX and box.right <= left + width + TOLERANCE_PX:
            return width
    return None


def measured_slack(frame: Frame, page: Page) -> int:
    """How much empty page is left at the foot, as the plan's own flow shows it.

    A page that continues holds one line at the column foot for `Continued on page N`
    (page kit §5), and the pour's own record takes that line off, so this does too. The
    page's furniture is not flow: the folio prints in the foot's own band (§2), and counting
    it as content measured every composed page as full — 64 `slack.record` findings against
    records the pour had made correctly.
    """
    content = page_content(frame, page)
    flow = [
        box for box in boxes_of(page) if box.primitive is None or box.primitive.role != FOLIO_ROLE
    ]
    deepest = max((box.bottom for box in flow), default=content.y)
    deepest = min(deepest, content.bottom)
    # No jump line holds a line at the foot (page kit §4, the owner's decision): the text runs
    # to the column's foot and the folio alone stands below it.
    return max(content.bottom - deepest, 0)
