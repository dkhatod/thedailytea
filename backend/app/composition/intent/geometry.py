"""The page box: one home for the numbers the measure and the renderer both use.

S1 measured a 3,814px continuation and a reviewer pointed out the category error: a
900px viewport is not a paper page, so "longer than the viewport" is not a verdict. This
module defines the page *before* anything is judged:

* the page box (width, height, margins) in CSS px at 96dpi;
* the content box that a page's blocks must fit;
* the text column inside the content box, which is what the measure is;
* the type step, so an estimate and a rendered line share one font size.

The renderer receives these numbers in the plan (`geometry`), so the browser lays out the
box the planner measured. `scripts/slice/surface/slice.js` sets them as CSS variables; the
CSS declares no competing width of its own.

What the reader does today, stated because it changes what pagination means:

* the reader draws the legacy composer's fixed 390x844 phone sheet and scales it; it does
  not paginate for the phone;
* this slice does **not** scale: the surface reflows, takes a separate phone plan, and
  paginates against the phone box below.

So a page here is a reflowed page at the format's own size. A4 and phone have different
content boxes, therefore different breaks, and the same source.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Final

from app.composition.intent import furniture
from app.composition.intent.picture_sizes import (
    PICTURE_MAX_SHARE_OF_PAGE,
    PictureBox,
    box_for,
    floor_px,
    max_px,
)

MM: Final[float] = 96 / 25.4  # CSS px per millimetre at 96dpi

# --- Pictures ---------------------------------------------------------------
#
# How small a picture may print, and why, lives in `picture_sizes.py`: one module for a floor a
# reader can see, a ceiling of one gesture, and the box between them. The names below are imported
# there and re-exported, because the box's `as_dict` and every caller of a page format read them
# through this module.


@dataclass(frozen=True)
class PageBox:
    """A page a reader could hold, and the box inside it that content must fit."""

    format: str
    page_w: float
    page_h: float
    margin_x: float
    margin_top: float
    margin_bottom: float
    header_h: float
    text_w: float
    font_px: float  # the size the page **draws**, not a proposal (TASK-DK0326)
    line_h: float
    para_gap: float
    columns: int = 1
    gutter: float = 0.0  # between the body's columns; the stance's grid sets both (DK0298-B)
    measure_w: float = 0.0  # what a one-column body draws at; 0 means `text_w`
    body_px: float = 0.0  # the stance's step, recorded by `grid_of`; must equal `font_px`
    # The stance's own column candidates and the band it reads them against, recorded by `grid_of`
    # so that `furniture.page_grid` can choose a page's count *before* a row is placed and state
    # the stance's band rather than a second copy of it. Empty means no stance (one column).
    counts_multi: tuple[int, ...] = ()
    rule_multi: tuple[int, int] = (0, 0)
    rule_single: tuple[int, int] = (0, 0)
    # The display steps a page's head may print at, as `(step, px, leading)` from the stance's
    # scale. A head is a box — a size over the lines it wraps to — so the paginator prices it from
    # these and never from a constant (`gap 1` of the hand-composed target).
    head_steps: tuple[tuple[str, float, float], ...] = ()
    # The page carries furniture that is not a source block: on the front page the kicker,
    # head, deck, byline, any plate and the stat; on a continuation the kicker, head and
    # jump. Capacity that ignores them measures the text and overflows the page.
    furniture_front: float = 300
    furniture_reading: float = 96
    # The folio (running foot) and the page's bottom rule. Measured overflow of the first
    # paginated render was exactly this height on both formats; it belongs to the page, so
    # it comes out of the content box rather than being discovered by a screenshot.
    folio_h: float = 0
    # The line the **dateline** prints on, at its own step (`caption`: 10.5px x 1.43 = 15.0 in
    # `broadside`). The first sheet's crown is the nameplate **and** this line, and a reading page
    # has no crown at all — so the front's extra reserve and this line together are the crown, and
    # neither alone is (`TASK-DK0347`). Zero when no stance states a scale (a caller with no
    # sequence), so such a plan states what it always did.
    dateline_px: float = 0

    @property
    def content_w(self) -> float:
        return self.page_w - 2 * self.margin_x

    @property
    def content_h(self) -> float:
        return self.page_h - self.margin_top - self.margin_bottom - self.header_h - self.folio_h

    @property
    def line_px(self) -> float:
        return self.font_px * self.line_h

    @property
    def chars_per_line(self) -> int:
        """Deliberately conservative: half an em per character, floored at 1."""
        return max(1, int(self.text_w // (self.font_px * 0.5)))

    def capacity(self, page_number: int) -> float:
        return furniture.room(self, page_number)

    def display_px(self, kind: str, chars: int) -> float:
        """What a display repeat costs the page it prints on, before anything is measured.

        A repeat is not furniture: it is a block, and the paginator places it. This is the
        bootstrap estimate for the first pass, from the repeat's own type step (a pull quote
        prints at 1.3rem with `line-height: 1.3`, so its line is about the body line; a
        number-with-clause prints a 3.2rem figure over a 0.82rem clause). The measured height
        replaces it on the next pass (`device_heights`), because a browser's line breaking is
        not an estimate. The rendered page is the check on both.
        """
        if kind == "pull_quote":
            per_line = max(1.0, self.content_w / (self.font_px * 1.3 * 0.5))
            lines = max(1, math.ceil(chars / per_line))
            return 2 * self.para_gap + lines * self.line_px + self.line_px * 0.6 + self.para_gap
        if kind == "figure":
            clause = max(1, math.ceil(chars / self.chars_per_line))
            return 2 * self.para_gap + 2 * self.font_px + clause * self.font_px * 1.45
        raise ValueError(f"no display rule for {kind!r}")

    @property
    def picture_floor_px(self) -> float:
        """The smallest height a picture may be reduced to and still be a picture."""
        return floor_px(self)

    @property
    def picture_max_px(self) -> float:
        """The most of the page one picture may take."""
        return max_px(self)

    def picture_box(self, natural_px: float, room_px: float) -> PictureBox:
        """How tall this picture prints in `room_px` of space: `picture_sizes.box_for`."""
        return box_for(self, natural_px, room_px)

    def as_dict(self) -> dict[str, float | int | str]:
        return {
            "format": self.format,
            "page_w": round(self.page_w, 2),
            "page_h": round(self.page_h, 2),
            "margin_x": round(self.margin_x, 2),
            "margin_top": round(self.margin_top, 2),
            "margin_bottom": round(self.margin_bottom, 2),
            "header_h": round(self.header_h, 2),
            "content_w": round(self.content_w, 2),
            "content_h": round(self.content_h, 2),
            "text_w": round(self.text_w, 2),
            "font_px": self.font_px,
            "line_h": self.line_h,
            "line_px": round(self.line_px, 2),
            "para_gap": self.para_gap,
            # No `columns`: the body grid is `furniture.page_grid`'s, not the sheet's (DK0316).
            "chars_per_line": self.chars_per_line,
            "furniture_front": self.furniture_front,
            "furniture_reading": self.furniture_reading,
            "folio_h": self.folio_h,
            "picture_floor_px": round(self.picture_floor_px, 2),
            "picture_max_px": round(self.picture_max_px, 2),
            "picture_max_share_of_page": PICTURE_MAX_SHARE_OF_PAGE,
        }


# A4 at 96dpi: 210 x 297 mm. Margins 18 mm sides, 16 mm top, 20 mm bottom, 32px running head.
A4: Final[PageBox] = PageBox(
    format="a4",
    page_w=210 * MM,
    page_h=297 * MM,
    margin_x=18 * MM,
    margin_top=16 * MM,
    margin_bottom=20 * MM,
    header_h=32,
    # The body fills the content box. A 544px column inside 657.6px left 113px of dead air on
    # every page, which the owner saw as an unbalanced sheet. The body is the 15px at 1.5 the
    # surface draws: 87.7 characters a box line, 42.2 in a drawn column (TASK-DK0326).
    text_w=210 * MM - 2 * 18 * MM,
    font_px=15,
    line_h=1.5,
    para_gap=11.7,  # `.body p { margin: 0 0 .78em }` at the drawn 15px
    # Chrome only: what the page prints around its blocks, which the source's own words decide
    # (kicker + head + deck + byline on a front; kicker + head on a continuation). The plate and
    # the notes are blocks and are counted in the page's measured use, so reserving for them
    # here double-counts.
    #
    # The orientation cues print **inside** the page's chrome where the chrome has room, and in
    # the text column where it does not, so a cue costs the story no height only when it prints on
    # the running head's line. Two dates, both real, because a reader's page is the witness and a
    # constant must show where it came from:
    # 2026-11-10 (first value) measured with both cues printed at the top and foot of the story
    # flow - front 303.4, continuation 139.5, of which 88.0px was the two cues (44.0 each);
    # 2026-11-10 (second value) after the cues moved into the folio and the running head:
    # continuation 139.5 -> 51.5, the same 51.5 the first measurement started from;
    # 2026-11-10 (third value) after the incoming cue moved to the head of the page: it keeps the
    # running head's line while that line holds the title in full beside it, which it does for a
    # 25-character title (190.2 + 138.9 of 468.5) but not for `image-heavy`'s 48-character one
    # (356 + 139 of 468.5). A cue in the column is a line of furniture: 16.8px of type at its own
    # margin-free box plus its 8.8px bottom margin = 25.6, measured on the rendered page. So the
    # reading reserve is 51.5 + 25.6 = 77.1, and 130.3 after the round on `468a3c2d` (+53.2 on
    # every A4 reading page). A human changes this constant and records both numbers; the render
    # compares itself with it and fails when the page prints **taller** than the box.
    furniture_front=303.4,
    furniture_reading=130.3,
    # Calibrated from the rendered page: the first paginated render was 32px over the box
    # on both formats, which is the folio plus its rule plus the running head's descenders.
    folio_h=73.5,
)

# The phone is a viewport, not paper: 390 x 844 CSS px, 16px sides, 52px running head.
PHONE: Final[PageBox] = PageBox(
    format="phone",
    page_w=390,
    page_h=844,
    margin_x=16,
    margin_top=12,
    margin_bottom=12,
    # Measured on the rendered phone page. Before 2026-11-10 the running head was one line and
    # 29.4px (22.8 of type + 5.6 padding + the 1px rule); the phone cannot hold the paper's name,
    # the page's role and a 190.2px title on one line (154.4px were left for the title), so the
    # title took the second row and the head measured **61.0px** on 2026-11-10 (16.8 of name,
    # 12.8 of row gap, 22.8 of title, 5.6 padding, the 1px rule). Both numbers are real; the
    # second is the one the page box reserves. The folio costs 75.9px (25.6 margin + 25.3 box +
    # the 1px rule), not 44 and 61: the 23.1px difference was the overflow on every phone page.
    header_h=61.0,
    text_w=358,
    font_px=15,
    line_h=1.5,
    para_gap=11.7,  # 0.78em of the drawn 15px, as on paper
    # Chrome only, measured on the rendered phone pages at 390 on 2026-11-10, with both
    # orientation cues printing (front 232.7, continuation 152.5), and again on the same day
    # with the cues moved into the folio and the running head: front 232.7 -> 221.4,
    # continuation 152.5 -> 64.6, which is where the first measurement started. The 23.1px that
    # used to make every phone page over its box was the page head wrapping to three lines
    # (75px against the 44px the box assumed), not the text; that is fixed in the stylesheet, so
    # this reserve is the source's own words alone.
    # 2026-11-10 (third value): the incoming cue prints on its own line inside the text column on
    # the phone, because the head's line has 154.4px for a 190.2px title and 138.9px of cue. A
    # cue in the column is 16.8px of type plus its 8.8px bottom margin = 25.6, measured on the
    # rendered page; the reading reserve is 64.6 + 25.6 = 90.2 and the front is unchanged (page 1
    # has no cue to continue from).
    furniture_front=221.4,  # drew 347.1 of chrome (+72.3); 221.4 is 125.7 short. See DK0339.
    furniture_reading=90.2,
    folio_h=75.9,
)

BOXES: Final[dict[str, PageBox]] = {"a4": A4, "phone": PHONE}

# A paragraph that would leave fewer lines than this at the foot of a page is a widow:
# the engine pushes it to the next page instead of ending the page on it.
MIN_END_LINES: Final[int] = 3


def box(format_name: str) -> PageBox:
    try:
        return BOXES[format_name]
    except KeyError:  # pragma: no cover - a closed set, refused loudly if it grows
        raise ValueError(f"unknown page format {format_name!r}: {sorted(BOXES)}") from None
