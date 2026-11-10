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

from dataclasses import dataclass
from typing import Final

MM: Final[float] = 96 / 25.4  # CSS px per millimetre at 96dpi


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
    font_px: float
    line_h: float
    para_gap: float
    columns: int = 1
    # The page carries furniture that is not a source block: on the front page the kicker,
    # head, deck, byline, any plate and the stat; on a continuation the kicker, head and
    # jump. Capacity that ignores them measures the text and overflows the page.
    furniture_front: float = 300
    furniture_reading: float = 96
    # The folio (running foot) and the page's bottom rule. Measured overflow of the first
    # paginated render was exactly this height on both formats; it belongs to the page, so
    # it comes out of the content box rather than being discovered by a screenshot.
    folio_h: float = 0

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
        """What a page can hold after its own furniture. Front pages carry more."""
        furniture = self.furniture_front if page_number == 1 else self.furniture_reading
        return max(1.0, self.content_h - furniture)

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
            "columns": self.columns,
            "chars_per_line": self.chars_per_line,
            "furniture_front": self.furniture_front,
            "furniture_reading": self.furniture_reading,
            "folio_h": self.folio_h,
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
    # every page, which the owner saw as an unbalanced sheet. At 18px this is about 73
    # characters, inside the reading floor; the column is the box.
    text_w=210 * MM - 2 * 18 * MM,
    font_px=18,
    line_h=1.5,
    para_gap=14,
    # Chrome only, measured on the rendered page at 1440: page-head 29 + kicker 16 + head 118 +
    # deck 51 + byline 17 = 231. The plate and the notes are blocks and are counted in the page's
    # measured use, so reserving for them here double-counts and left the front at 44% of its box.
    furniture_front=231,
    furniture_reading=110,
    # Calibrated from the rendered page: the first paginated render was 32px over the box
    # on both formats, which is the folio plus its rule plus the running head's descenders.
    folio_h=73.5,
)

# The phone is a viewport, not paper: 390 x 844 CSS px, 16px sides, 44px running head.
PHONE: Final[PageBox] = PageBox(
    format="phone",
    page_w=390,
    page_h=844,
    margin_x=16,
    margin_top=12,
    margin_bottom=12,
    header_h=44,
    text_w=358,
    font_px=17,
    line_h=1.5,
    para_gap=13,
    # The phone page's own head and folio are taller than the A4 equivalent, measured:
    # without this the page renders 23px over its box on every page, with or without
    # a device.
    # Phone chrome is taller (the head wraps further) but the same rule: chrome only.
    furniture_front=300,
    furniture_reading=173,
    folio_h=61,
)

BOXES: Final[dict[str, PageBox]] = {"a4": A4, "phone": PHONE}

# A paragraph that would leave fewer lines than this at the foot of a page is a widow:
# the engine pushes it to the next page instead of ending the page on it.
MIN_END_LINES: Final[int] = 3

# A heading needs at least this much room after it for its own block, or it moves on.
HEADING_LOOKAHEAD_PX: Final[float] = 3 * A4.line_px


def box(format_name: str) -> PageBox:
    try:
        return BOXES[format_name]
    except KeyError:  # pragma: no cover - a closed set, refused loudly if it grows
        raise ValueError(f"unknown page format {format_name!r}: {sorted(BOXES)}") from None
