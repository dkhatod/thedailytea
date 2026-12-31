"""The pour: every section of the edition, placed page by page as `flow.js` places them.

Page kit §7.2 gives the procedure: a section's head stays whole except an oversized lead.
Its stream fills the first column to the foot, then the second, then the first of the next
page; where a stream ends, its two columns are made level; a rule separates two sections
on one page. Page kit §7.5 gives the five moves that close a short page, in order.

This module is the port of `flow.js`'s `place()`: the same steps, in the same order, with
the browser's measurement replaced by the parts the block renderer set. It chooses no
number: the page's slack, the moves, the scale step and the end panel's room all come from
the style.

The procedure is split across three mixins of `_Pour`, each owning one lane of it: the
page in hand (`pour_page`), the section's placement (`pour_section`) and the column
engine (`pour_fill`). The session state they share is declared in `pour_state`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import Page
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..beat.dark_room import room_page_palette
from ..columns import Item
from ..plan_assemble import Edition
from ..section_pour import drive
from ..section_types import Section
from .pour_fill import _PourFill
from .pour_membership import _blocks_on
from .pour_page import _PourPage
from .pour_section import _PourSection
from .pour_state import PAGES_ALLOWANCE, _PageState, page_bound


@dataclass(frozen=True)
class Poured:
    """What a pour gives back: the pages, the room the last one leaves, and what it crowned."""

    pages: list[Page]
    end_room_px: int
    crowns: list[Reason] = field(default_factory=list)
    """The crowned desk casts this pour printed, as `layout.desk_crowned` reasons."""
    reached: list[Reason] = field(default_factory=list)
    """The listings that asked the material for more days, as `layout.listing_reached` reasons."""


class _Pour(_PourPage, _PourSection, _PourFill):
    """The state a pour carries between sections: the page it is on, and what it printed.

    The lanes it owns are the three mixins: the page in hand, the section's placement and
    the column engine. This class initialises the state they share and nothing else.
    """

    def __init__(
        self,
        *,
        style: Style,
        frame: Frame,
        cuts: Mapping[str, Cut],
        edition: Edition,
        offset: int,
        reserve_px: int = 0,
        max_pages: int = PAGES_ALLOWANCE,
        rundown: Section | None = None,
    ) -> None:
        self.max_pages = max_pages
        self.style = style
        self.frame = frame
        self.cuts = cuts
        self.edition = edition
        self.offset = offset
        self.reserve = reserve_px
        self.run = rundown
        #: The rundown's rows by group name: a page that falls short takes from here (§7.4 step 6).
        self.pool: dict[str, list[Item]] = (
            {group.label: list(group.rows) for group in rundown.groups} if rundown else {}
        )
        #: The group the last feature printed belongs to, which is whose rows a page starts.
        self.last_group = ""
        self.rundown_started = False
        self.top = frame.margin_top_px
        self.bottom = frame.height_px - frame.margin_bottom_px
        self.column_widths = list(frame.columns_px)
        self.pages: list[_PageState] = []
        #: The crowned desk casts this pour printed, stated as `layout.desk_crowned` reasons.
        self.crowns: list[Reason] = []
        self.reached: list[Reason] = []
        self.page = _PageState(n=offset + 1, y=self.top)


def pour(
    sections: Sequence[Section],
    *,
    style: Style,
    frame: Frame,
    cuts: Mapping[str, Cut],
    edition: Edition,
    offset: int,
    reserve_px: int = 0,
    max_pages: int | None = None,
) -> Poured:
    """Pour every section onto pages, and say what room the last page leaves.

    `reserve_px` is the room the end panel needs: it is held back on the last page of the last
    section, so the edition can close on it (§7.6).
    """
    bound = (
        max_pages
        if max_pages is not None
        else page_bound(
            items=sum(
                section.item_count() + sum(len(part.lines) for part in section.head)
                for section in sections
            )
        )
    )
    # The rundown is **found**, not assumed last: the colophon is appended after it, so
    # `sections[-1]` was the colophon and every page poured with no rows to fill with — 744 px
    # of air on the art paper's p5 (edition 12, 3 Dec 2026).
    run = next((section for section in reversed(sections) if section.groups), None)
    state = _Pour(
        style=style,
        frame=frame,
        cuts=cuts,
        edition=edition,
        offset=offset,
        reserve_px=reserve_px,
        max_pages=bound,
        rundown=run,
    )
    drive(state, sections)
    state.close_page()
    # A page states the desk whose section printed it (contract: `Page.desk`): the pour knew
    # the section, never the desk, so every desk page came out with no desk and no ground (the
    # 1 Dec YouTube page: stock true, cream paper, no Look). The mapping is read once, here.
    desk_of: dict[str, str] = {}
    for section in sections:
        if section.desk_id and section.section_id:
            desk_of.setdefault(section.section_id, section.desk_id)
    pages = [
        Page(
            n=page.n,
            role="body",
            section=page.section,
            desk=page.desk_id or desk_of.get(page.section or "", ""),
            stock=page.stock,
            palette=room_page_palette(style, page.stock_ground) if page.stock_ground else None,
            air=page.air,
            slack_px=page.slack,
            primitives=page.primitives,
            fit=page.fit,
            finding=page.finding,
            blocks=_blocks_on(page.primitives, edition.item_id),
            feats=page.feats,
            rids=page.rids,
        )
        for page in state.pages
    ]
    room = 0
    if pages:
        deepest = max(
            (p.y_px + p.h_px for p in pages[-1].primitives),
            default=frame.margin_top_px,
        )
        room = max(frame.height_px - frame.margin_bottom_px - deepest, 0)
    return Poured(pages=pages, end_room_px=room, crowns=state.crowns, reached=state.reached)
