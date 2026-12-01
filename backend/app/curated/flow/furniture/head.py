"""The running head and the folio: what every body page says about itself (page kit §2).

The head is the section's name on the left and one label on the right, over a rule
(magazine.html `.rh`): a label at 12 px on a 14 px line, 6 px of space under it, the rule,
and 12 px before the flow. The folio is the paper's name, the page's number and the
preset's name, at 11 px on its own line, 34 px above the page's foot (`.folio`).

Both are furniture: they name the page and print no item. A page that may breathe — the
cover — prints no head, and the cover and the back cover keep their own inset, which is
where `inset()` comes from: a page with no running head starts a band higher and ends below
the folio's band, because nothing else reserves that room. Both numbers are the style's
(`paper.json`), never this module's arithmetic.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..blocks import Part
from ..errors import FlowError
from ..keyed import Keyed
from ..write import parts_primitives
from .page import render
from .words import edition_words

#: The head's band: its line of type, 11 px under it, the rule, and 15 px before the flow.
#: edition.html's own arithmetic: "24 + 11 + 1 + 15 = 51" — with the section's 20/23 role the
#: line is 23 px, so the band is 50 and the 1 px it would have left is air above the head.
HEAD_BAND_PX = 50

#: The folio's distance from the page's foot is the FRAME's (`folio_bottom_px`, from the
#: token sheet's grid): 34 px on the sheet, 18 px on the phone, where a foot is nearer the edge.

#: The mark a folio prints when the label cannot hold the accent's own words (v7's own mark).
ACCENT_MARK = "\u25a0"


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
    cover (the checker reads `data-inset`, page kit §9). Every frame states its own four
    boxes — `body`, `contents`, `cover` and `back-cover` — in `paper.json`, and a page with
    no box is a style fault: the composer invents no number, because an invented box printed
    the cover 80 px too high for a whole round and no test saw it.
    """
    stated = frame.insets.get(role)
    if stated is None:
        raise FlowError(
            f"the frame `{frame.frame_id}` states no inset for a `{role}` page: "
            f"it has {sorted(frame.insets)}"
        )
    return PageBox(top_px=stated.top_px, bottom_px=frame.height_px - stated.bottom_px)


def head_fits(style: Style, frame: Frame) -> bool:
    """Whether the page's top inset leaves the head's own band above the flow.

    The head stands in the page's margins (page kit §2), and the page's box starts at its
    inset: a frame whose inset starts at the flow's top has no band for a head. The sheet's
    phone grid is the reference's own page — type starts 60 px from the top, as phone-reader.html
    draws it, and no running head — so the phone prints no head; A4's inset starts at 56 and
    its flow at 107, which is a band, so A4 prints one.
    """
    body = frame.insets.get("body")
    if body is None:
        return True
    return frame.margin_top_px - HEAD_BAND_PX >= body.top_px


def folio_band(style: Style, frame: Frame) -> int:
    """The room the folio takes at the page's foot: its frame's distance and its own line.

    A body page pours to the flow's foot and never reaches this, but a page that spreads its
    spare height to fill its box would print over the folio.
    """
    line = frame.type_scale.spec("folio", style.types["folio"]).line_px
    # A page box edge is a whole pixel even when the role is set on a half-pixel cell.
    return round(frame.folio_bottom_px + line)


def print_box(style: Style, frame: Frame, role: str) -> PageBox:
    """The box a page may print into: its inset, less the folio's band at the foot."""
    box = inset(style, frame, role)
    return PageBox(
        top_px=box.top_px,
        bottom_px=min(box.bottom_px, frame.height_px - folio_band(style, frame)),
    )


def cover_box(
    style: Style,
    plan: EditorialPlan,
    frame: Frame,
    cuts: Mapping[str, Cut],
) -> PageBox:
    """The cover's box, less the folio's real height when its name wraps (phone).

    `print_box` reserves the folio's one-line band, which is right on A4. On a narrower frame
    the cover's folio may wrap, so the reserved band is short and the list or extent printed
    into the folio (Luna's r6 shots, 17 November). The box ends above the folio's actual
    line(s); the cover's own fit cuts then say `fit.cover_list_cut` / `fit.cover_end_cut` as
    they do on A4.
    """
    box = print_box(style, frame, "cover")
    reserve = folio_height(style, plan, frame, cuts, cover=True)
    return PageBox(
        top_px=box.top_px,
        bottom_px=min(box.bottom_px, frame.height_px - frame.folio_bottom_px - reserve),
    )


def head(
    style: Style,
    plan: EditorialPlan,
    frame: Frame,
    *,
    section: str | Keyed,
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
    parts = render(
        style, "running-head", words, frame.content_px, cuts, type_scale=frame.type_scale
    )
    primitives, _ = parts_primitives(parts, frame.margin_left_px, top, frame.content_px)
    return primitives


def folio(
    style: Style,
    plan: EditorialPlan,
    frame: Frame,
    n: int,
    *,
    cuts: Mapping[str, Cut],
    section: str = "",
    cover: bool = False,
    note: str = "",
) -> list[Primitive]:
    """The foot: the paper's name at the left, the page's number, and the page's own label.

    ADR §8: the folio prints the section's name, and the preset's name prints once, on the
    cover. So a body page's folio states its section (`section`), the cover's states the
    preset (`plan.label`), and the internal shape names (`Cover · sections`) never print:
    they were the cover's own vocabulary, not the reader's. More5's back rooms (`More`,
    `Colophon`) are their own rooms: flow passes that word as `section`, so the reader knows
    where they are instead of reading the weekend's name on the back of the paper.

    `note` is the page's one clause about a choice it made: the accent its article's pictures
    lent it (ADR-0113 §2), written as "colour: green, named in the text". It joins the
    right-hand label, which is the slot the reference's own folio uses
    (`harness-local/review/eye-2026-12-01/`). A clause the label cannot hold on one line falls
    back to the accent mark alone, so a wider folio never prints into the flow above it.
    """
    words = {
        **edition_words(style, plan),
        "page.n": str(n),
        "edition.label": plan.label if cover else _labelled(section, note),
        "cover.shape": "",
    }
    parts = render(style, "folio", words, frame.content_px, cuts, type_scale=frame.type_scale)
    if note and _wraps(parts, style, frame):
        # The clause did not fit the label's line: the folio keeps the accent's mark.
        words["edition.label"] = _labelled(section, ACCENT_MARK)
        parts = render(style, "folio", words, frame.content_px, cuts, type_scale=frame.type_scale)
    reserve = max((part.height_px for part in parts), default=0)
    top = frame.height_px - frame.folio_bottom_px - reserve
    primitives, _ = parts_primitives(parts, frame.margin_left_px, top, frame.content_px)
    return primitives


def folio_height(
    style: Style,
    plan: EditorialPlan,
    frame: Frame,
    cuts: Mapping[str, Cut],
    *,
    section: str = "",
    cover: bool = False,
) -> int:
    """How tall the folio really prints in this frame: one line, or more when it wraps.

    `folio_band` reserves one line, which is right on A4. A narrow frame's measure may wrap a
    folio slot, so a cover that reserved one line printed its list into the folio's upper line
    (Luna's phone shots, 17 November). The cover asks this question, so its room is the room
    the folio actually takes.
    """
    words = {
        **edition_words(style, plan),
        "page.n": "1",
        "edition.label": plan.label if cover else section,
        "cover.shape": "",
    }
    parts = render(style, "folio", words, frame.content_px, cuts, type_scale=frame.type_scale)
    return max((part.height_px for part in parts), default=0)


def head_band(parts: list[Part]) -> int:
    """How much room the head takes from the top of a page, rule and gap included."""
    return HEAD_BAND_PX


def _labelled(section: str, note: str) -> str:
    """The folio's right-hand label: the page's own name, and its one clause about itself."""
    if not note:
        return section
    return f"{section} \u00b7 {note}" if section else note


def _wraps(parts: Sequence[Part], style: Style, frame: Frame) -> bool:
    """Whether the drawn folio takes more than its one reserved line."""
    line = frame.type_scale.spec("folio", style.types["folio"]).line_px
    return max((part.height_px for part in parts), default=0) > line
