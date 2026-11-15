"""The running head and the folio: what every body page says about itself (page kit §2).

The head is the section's name on the left and one label on the right, over a rule
(magazine.html `.rh`): a label at 12 px on a 14 px line, 6 px of space under it, the rule,
and 12 px before the flow. The folio is the paper's name, the page's number and the
preset's name, at 11 px on its own line, 34 px above the page's foot (`.folio`).

Both are furniture: they name the page and print no item. A page that may breathe — the
cover — prints no head, and the cover and the back cover keep their own inset, which is
where `inset()` comes from: a page with no running head starts 80 px higher and ends below
the folio's band, because nothing else reserves that room.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..blocks import Part
from ..write import parts_primitives
from .page import render
from .words import edition_words

#: The head's band: its line of type, 11 px under it, the rule, and 15 px before the flow.
#: edition.html's own arithmetic: "24 + 11 + 1 + 15 = 51, which leaves a flow area of 912".
HEAD_BAND_PX = 51

#: A page that prints no running head may run its content down to the checker's inset for
#: it: magazine.html's `data-inset="56 74 30 74"` (page kit §9 reads the inset, not the DOM).
#: This is the default a role gets when its frame states no box; the magazine's a4 frame
#: states its own in `paper.json` and those numbers win.
NO_HEAD_INSTET_BOTTOM_PX = 30

#: The page roles that print no running head, so their box reaches past the folio's band.
#: The contents prints a head at the top of a body page, so it is not one of them.
NO_HEAD_ROLES = ("cover", "back-cover")

#: Where the folio's line sits above the page's foot (magazine.html `.folio{bottom:34px}`).
FOLIO_BOTTOM_PX = 34


@dataclass(frozen=True)
class PageBox:
    """A page's content box in the page's own coordinates: both edges are `y` on the page.

    `Inset` in `contracts.style` states the same box as two distances from the page's edges,
    because that is how a style writes it (`data-inset="56 74 30 74"`). A page that draws
    needs the edges, so `inset()` converts once and every caller below works in `y`.
    """

    top_px: int
    bottom_px: int

    @property
    def height_px(self) -> int:
        return self.bottom_px - self.top_px


def inset(style: Style, frame: Frame, role: str) -> PageBox:
    """The page's content box for its role: a body page, or a page that prints no head.

    magazine.html's page body is `56 74 104 74` for a headed page and `56 74 30 74` for the
    cover (the checker reads `data-inset`, page kit §9). The style states a box for `body`,
    `contents`, `cover` and `back-cover` in `paper.json`, and a stated box wins. A role the
    style does not state falls back to the margins, so a style written before the inset
    existed still composes.
    """
    stated = frame.insets.get(role)
    if stated is not None:
        return PageBox(top_px=stated.top_px, bottom_px=frame.height_px - stated.bottom_px)
    # A page that prints no running head takes back the band the head would have used, and it
    # may run to the checker's inset for a page with no head.
    bottom = NO_HEAD_INSTET_BOTTOM_PX if role in NO_HEAD_ROLES else frame.margin_bottom_px
    return PageBox(
        top_px=frame.margin_top_px - HEAD_BAND_PX,
        bottom_px=frame.height_px - bottom,
    )


def head(
    style: Style,
    plan: EditorialPlan,
    frame: Frame,
    *,
    section: str,
    label: str,
    cuts: Mapping[str, Cut],
    top_px: int | None = None,
) -> list[Primitive]:
    """The running head: the section's name, one label, and the rule under them.

    With no `top_px` it sits in the frame's top margin, its rule 12 px above the flow, which
    is where a page keeps its head when the frame's margins already leave room for one.
    """
    top = frame.margin_top_px - HEAD_BAND_PX if top_px is None else top_px
    words = {**edition_words(style, plan), "section.name": section, "section.label": label}
    parts = render(style, "running-head", words, frame.content_px, cuts)
    primitives, _ = parts_primitives(parts, frame.margin_left_px, top, frame.content_px)
    return primitives


def folio(
    style: Style,
    plan: EditorialPlan,
    frame: Frame,
    n: int,
    *,
    cuts: Mapping[str, Cut],
) -> list[Primitive]:
    """The foot: the paper's name at the left, the page's number, the preset at the right."""
    words = {**edition_words(style, plan), "page.n": str(n)}
    parts = render(style, "folio", words, frame.content_px, cuts)
    top = frame.height_px - FOLIO_BOTTOM_PX - max((part.height_px for part in parts), default=0)
    primitives, _ = parts_primitives(parts, frame.margin_left_px, top, frame.content_px)
    return primitives


def head_band(parts: list[Part]) -> int:
    """How much room the head takes from the top of a page, rule and gap included."""
    return HEAD_BAND_PX
