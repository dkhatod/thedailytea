"""The pour: every section of the edition, placed page by page as `flow.js` places them.

Page kit §7.2 gives the procedure: a section's head stays whole except an oversized lead.
Its stream fills the first column to the foot, then the second, then the first of the next
page; where a stream ends, its two columns are made level; a rule separates two sections
on one page. Page kit §7.5 gives the five moves that close a short page, in order.

This module is the port of `flow.js`'s `place()`: the same steps, in the same order, with
the browser's measurement replaced by the parts the block renderer set. It chooses no
number: the page's slack, the moves, the scale step and the end panel's room all come from
the style.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import Page
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from . import compose_page, paging, plate
from .beat.room import room_page_palette
from .block_layout import height_of
from .blocks import Part
from .columns import Item, fill_column, need
from .crown import CrownedFiller
from .driver import drive
from .errors import FlowError
from .fits import share_gaps, share_px
from .head_split import head_pages
from .pieces import gap
from .plan import Edition
from .pour_membership import _blocks_on, _feature_printed, _rows_left, _rundown_row_id, own_end
from .pour_state import (
    FILLER_MAX_ROWS,
    FILLER_MIN_ROOM_PX,
    PAGES_ALLOWANCE,
    _Mark,
    _PageState,
    _Taken,
    page_bound,
)
from .section_types import Section
from .tempo import TEMPO_YIELD, held_over
from .write import column_primitives, head_primitives, rule_primitive


@dataclass(frozen=True)
class Poured:
    """What a pour gives back: the pages, the room the last one leaves, and what it crowned."""

    pages: list[Page]
    end_room_px: int
    crowns: list[Reason] = field(default_factory=list)
    """The crowned desk casts this pour printed, as `layout.desk_crowned` reasons."""
    reached: list[Reason] = field(default_factory=list)
    """The listings that asked the material for more days, as `layout.listing_reached` reasons."""


class _Pour:
    """The state a pour carries between sections: the page it is on, and what it printed."""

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

    # --- the page -----------------------------------------------------------------
    def open_page(
        self,
        *,
        stock: bool = False,
        air: bool = False,
        section: str = "",
        stock_ground: str | None = None,
    ) -> None:
        """Start a new page. The first one is already open; a stock page keeps its air."""
        if self.page.primitives or self.page.y > self.top:
            self.close_page()
            self.page = _PageState(n=len(self.pages) + self.offset + 1, y=self.top)
        self.page.stock = stock
        self.page.stock_ground = stock_ground
        self.page.air = air or stock
        if section:
            self.page.section = section

    def close_page(self) -> None:
        """Finish the page in hand: its slack, its fit record, and the number it runs to."""
        if self.page.closed:
            return
        self.page.closed = True
        if not self.page.primitives:
            return
        # A head with no story is a contents line, not a page with a folio. Skipping
        # here keeps the following pages' numbers continuous (fullstory's News p5).
        section = str(self.page.section)
        content = {"body", "deck", "title", "credit", "picture", "heading", "numeral", "quote"}
        if section not in ("cover", "contents", "more", "colophon") and not any(
            primitive.role in content for primitive in self.page.primitives
        ):
            return
        self._grow()
        self._filler()
        # A band's foot rule closes two cells, but at the page's own foot it is a
        # short bar with no story under it (heavy-14 News p4). The last ink on a
        # page is a story, never that stub.
        if self.page.primitives:
            bottom = max(part.y_px + part.h_px for part in self.page.primitives)
            trailing = {
                id(part)
                for part in self.page.primitives
                if part.type == "rule"
                and part.y_px + part.h_px >= bottom - 1
                and part.w_px < self.frame.content_px
            }
            if trailing:
                self.page.primitives = [
                    part for part in self.page.primitives if id(part) not in trailing
                ]
        if not self.page.primitives:
            return
        if len(self.pages) >= self.max_pages:
            raise FlowError(f"the pour passed its bound of {self.max_pages} pages; a rule loops")
        self.page.n = self.offset + len(self.pages) + 1
        deepest = max((p.y_px + p.h_px for p in self.page.primitives), default=self.top)
        self.page.slack = max(self.bottom - deepest, 0)
        if self.page.slack > 0:
            self.page.fit.append(
                {
                    "step": 5,
                    "code": "fit.leave_slack_at_foot",
                    "params": {"slack_px": self.page.slack},
                }
            )
        self.pages.append(self.page)

    # --- one section ---------------------------------------------------------------
    def section(
        self, section: Section, *, last: bool = False, yields: bool = False
    ) -> Section | None:
        """Place one section: its head, then its stream, page by page.

        `last` is the section the edition ends with: the room kept for the end panel stands
        on its pages, so the panel has somewhere to close the edition (§7.6). A section that
        states `width_px` pours into one column of that width — the rundown's 520 px block
        (`magazine.html`'s `.groups`) — and the frame's columns come back after it.

        `yields` is the tempo rule (`tempo.py`): the section stops at its first page break and
        hands back what is left of it, for the caller to pour after the next section.
        """
        widths, self.column_widths = self.column_widths, self._columns_of(section)
        try:
            if (
                section.desk_id
                and self.page.desk_id
                and section.desk_id != self.page.desk_id
                and (section.items or section.head or section.groups or section.pages)
            ):
                self.open_page()
            return self._place(section, last=last, yields=yields)
        finally:
            if section.desk_id and self.page.primitives:
                self.page.desk_id = section.desk_id
            self.column_widths = widths

    def _state_crowns(self, filler: object) -> None:
        """State every crown a department printed, once, as the edition's own reason.

        The params come from the filler's own record (`CrownedFiller.stated`), which names
        both items the crowned band printed: the lead it crowned and the companion whose
        brief was cut, because a cut the reader sees is a cut the record names.
        """
        if not isinstance(filler, CrownedFiller):
            return
        for params in filler.stated():
            self.crowns.append(Reason(kind="layout", code="layout.desk_crowned", params=params))

    def _columns_of(self, section: Section) -> list[int]:
        """The columns a section pours into: its own one block, or the frame's columns."""
        return [section.width_px] if section.width_px is not None else self.column_widths

    def _place(self, section: Section, *, last: bool, yields: bool = False) -> Section | None:
        if section.pages is not None:
            # A page-format department is composed, not poured: the filler fills one page at a
            # time to the foot, and the pour gives it the page, its number and its head
            # (`flow/compose_page.py`, the owner's mixed-spread grammar §15).
            if isinstance(section.pages, CrownedFiller):
                # A crown stands on the spread's opener page, and only the pour numbers pages.
                section.pages.page_number = lambda: self.page.n
            paging.place(self, section, last=last)
            self._state_crowns(section.pages)
            return None
        items, head = self._material(section)
        if section.groups:
            self.rundown_started = True
        if not items and not head:
            return None
        # An air page belongs to its section. The next section must not take its
        # deliberately quiet field merely because it normally starts in place.
        if self.page.air and self.page.primitives:
            self.open_page()
        starts_fresh = section.starts_page
        head_height = height_of(head)
        reserve = self.reserve if last else 0
        mark = self._mark()
        if starts_fresh and self._stands_hollow(head_height, section):
            # **A hollow page is shared, not wasted.** A section that starts a fresh page by
            # rule opens it on a sheet that already carries a body's last words and 74 % of its
            # foot (the art paper's p5, edition 13): the reader paid for that sheet. The
            # section's head and first lines stand under what is there, and the next page is
            # opened only when the room left cannot hold them. Measured, never assumed: the
            # pouring rule below keeps its old answer when the head does not fit.
            self._share_hollow(section)
        elif starts_fresh:
            self.open_page(
                stock=section.stock,
                air=section.air,
                section=section.section_id,
                stock_ground=section.stock_ground,
            )
        elif (
            self.page.y > self.top
            and (self.page.y + self.style.tokens.spacing_px[2] * 2 + head_height + 96 > self.bottom)
            and not self._fills_large_room(head_height)
        ):
            # §7.5: a section whose head fits but whose first lines do not moves whole —
            # unless the room it would leave is a gap the reader sees, in which case the head
            # stands in it and the lines run on (`_fills_large_room`, the knob).
            self.close_page()
            self.page = _PageState(n=len(self.pages) + self.offset + 1, y=self.top)
        fresh = self.page.y == self.top
        # §7.2: a head the section's own first item cannot stand under prints here and the stream
        # runs on without it; a fresh page would leave it the same room again (evidence/chrome4/).
        if self.page.y <= self.top:
            # **A pull quote is a fill, never a page.** The owner's rule (§13) is that a
            # story's own words set large stand *beside* its body; a quote that would open a
            # page stands alone on it, and the reader gets a page of air (the art paper's p5,
            # edition 20: one 19-word quote and its tail at 74 % air). Its tail goes with it:
            # the line that says where the rest continues is the body's last line, not a page.
            dropped = [item for item in items if _fills_never_starts(item)]
            if dropped:
                items = [item for item in items if not _fills_never_starts(item)]
                for item in dropped:
                    self.page.fit.append(
                        {
                            "step": 5,
                            "code": "layout.fill_needs_a_page",
                            "params": {"group": str(item.group_id or "")[:12]},
                        }
                    )
        first = next((item for item in items if item.kind != "gap"), None)
        continued_head = (
            head_height > 0
            and first is not None
            and head_height + need((first,), 0) > self.bottom - self.top
        )
        self._begin(section)
        index = 0
        while index < len(items):
            while index < len(items) and items[index].kind == "gap":
                index += 1
            if index >= len(items):
                break
            available = self.bottom - self.page.y
            limit = available - reserve
            filled = (
                self._level(items, index, limit)
                if limit >= self.style.tokens.spacing_px[1]
                else None
            )
            if filled is not None:
                self._write(filled)
                index = filled.end
                if index < len(items):
                    # A body's page ends where its piece's run ends; the next page opens
                    # with the block it could not take (curated-edition-design §13).
                    self.close_page()
                    self.page = _PageState(n=len(self.pages) + self.offset + 1, y=self.top)
                    fresh = True
                    mark = self._mark()
                    continue
                break
            moves: list[str] = []
            taken = self._fill(items, index, available, moves)
            if last and taken.end >= len(items):
                # The rest fits the page, but not with the end panel under it: print it at
                # the page's own height and let the panel take the back cover (§7.6).
                self._write(self._level(items, index, available) or taken)
                index = len(items)
                break
            if taken.items_placed == 0:
                if continued_head:
                    self.close_page()
                    self.page = _PageState(n=len(self.pages) + self.offset + 1, y=self.top)
                    continued_head = False
                    fresh = True
                    mark = self._mark()
                    continue
                if self._roll_back(mark):
                    # A head that printed nothing under it went to the next page with its
                    # section, and `_roll_back` took it back with the page it stood on: the
                    # fresh page prints it again, so a section never loses its line (§15
                    # rule 1). `_roll_back` refuses when the head already stood at the top,
                    # so this cannot re-print the same head twice.
                    self._begin(section)
                    mark = self._mark()
                    continue
                if self.page.y > self.top and not fresh:
                    # Move once. A section that already stands on a fresh page does not
                    # move again: that loop re-printed its head forever (the phone frame).
                    self.close_page()
                    self.page = _PageState(n=len(self.pages) + self.offset + 1, y=self.top)
                    self._begin(section)
                    fresh = True
                    mark = self._mark()
                    continue
                # The page is empty and still placed nothing. If the item itself fits the page,
                # its keep-with chain or its orphan need was measured against a COLUMN, not the
                # page: a widow rule may not burn a page, and "taller than the page" would be a
                # reason that is not true (live-refetched-full phone p10: an 18 px line called
                # taller than a 724 px page). The item prints alone; the chain follows.
                page_px = self.bottom - self.top
                if items[index].height_px <= page_px:
                    self._write(
                        _Taken(
                            [[items[index]], *([] for _ in self.column_widths[1:])],
                            index + 1,
                            1,
                        ),
                        room_px=available,
                    )
                    index = index + 1
                    fresh = False
                    continue
                # An item taller than a page prints anyway, and the page records it: a flow
                # may not lose a word (page kit §7.3, flow.js's "taller than the page").
                self.page.finding = Reason(
                    kind="limit",
                    code="fit.item_taller_than_page",
                    params={"item_px": items[index].height_px, "page_px": page_px},
                )
                # One item, printed in the first column alone: every column is stated, so the
                # writer's zip and the page's widths agree.
                taken = _Taken(
                    [[items[index]], *([] for _ in self.column_widths[1:])], index + 1, 1
                )
            self._write(taken, room_px=available)
            fresh = False
            index = taken.end
            while index < len(items) and items[index].kind == "gap":
                index += 1
            if index < len(items) and yields:
                self.page.fit.append(
                    {"step": 5, "code": TEMPO_YIELD, "params": {"section": section.section_id}}
                )
                return held_over(section, items[index:])
            if index < len(items):
                # No jump line (page kit, the owner's decision of 16 November): the text runs
                # on to the next page and the room the label took goes back to it.
                from_page = len(self.pages) + self.offset + 1
                self.close_page()
                self.page = _PageState(n=from_page + 1, y=self.top)
                fresh = True
                mark = self._mark()
        self._reach(section, reserve)
        # The page stays open: the next section prints under this one after a rule (§7.2).
        # `flow.js` closes a page only for a head that must move, an item taller than the
        # page, a continuation and the end panel.
        return None

    def _reach(self, section: Section, reserve: int) -> None:
        """A listing asks the material for whole days, into the room its last page leaves.

        The editor offered the dated rows past the window; only the pour knows how much of the
        page is left. A day prints whole or not at all, in time order, and the first day that
        does not fit ends the ask: no page is opened for an offer, and what is not printed stays
        in More. The paper states the reach it made, with the two rows that bound it.
        """
        offers = section.offers
        if offers is None or self.page.air or not self.page.primitives:
            return
        days = rows = 0
        for day in offers.days:
            room = self.bottom - self.page.y - reserve
            taken = self._level(day, 0, room) if room >= self.style.tokens.spacing_px[1] else None
            if taken is None or taken.end < len(day):
                break
            self._write(taken)
            days += 1
            rows += len({item.item_id for item in day if item.item_id})
        if not days:
            return
        params = {
            "desk": section.desk_id or "",
            "window_days": offers.window_days,
            "reach_days": offers.reach_days,
            "days": days,
            "rows": rows,
        }
        self.page.fit.append({"step": 5, "code": "layout.listing_reached", "params": params})
        self.reached.append(Reason(kind="layout", code="layout.listing_reached", params=params))

    # --- the rundown's rows, before and during the pour -----------------------------
    def _material(self, section: Section) -> tuple[list[Item], list[Part]]:
        """A section's items and head: the ones it holds, or the rundown's, built now.

        The rundown states groups instead of items, because a short page before it may take
        some of its rows (§7.4 step 6). Its counts are printed for the rows it still holds.
        """
        if not section.groups:
            return list(section.items), list(section.head)
        items = self._rundown_items()
        head = list(section.head_of(_rows_left(self.pool))) if section.head_of else []
        return items, head

    def _rundown_items(self) -> list[Item]:
        """The rundown's rows still to print: each group's name and count, then its rows."""
        items: list[Item] = []
        for label, rows in self.pool.items():
            if not rows:
                continue
            if items:
                items.append(gap(self.style.tokens.spacing_px[2]))
            items.append(self._group_head(label)(len(rows)))
            items.extend(rows)
        return items

    def _group_head(self, label: str) -> Callable[[int], Item]:
        """The block that prints one group's name and the number of its rows left."""
        for group in self.run.groups if self.run else ():
            if group.label == label:
                return group.head
        raise FlowError(f"the rundown has no group `{label}`")

    def _record_grow(self, head: Sequence[Part], start: int, top_px: int) -> None:
        """Remember a head's picture that may take the room the page leaves (§7.5 step 2)."""
        self.page.grow = plate.record(self.frame, tuple(head), start, top_px)

    def _grow(self) -> None:
        """§7.5 step 2: the picture in the page's head takes the room the page leaves."""
        self.page, _moved, _record = plate.grow_head(
            self.page, self.frame, self.bottom, self.frame.line_px
        )

    def _filler(self) -> None:
        """A page that falls short starts the rundown rows of its own group (§7.4 step 6).

        `flow.js`'s `filler()`: the rule over them, the group's name and its count, then as
        many of its rows as the room holds. Twelve rows at most, and they are the rundown's
        block, so they print in its one column (§5) and not in the page's. The rows leave the
        rundown, so its heads count what is left.
        """
        rows = self.pool.get(self.last_group) if self.run is not None else None
        if not rows or self.rundown_started or self.run is None or self.page.air:
            return
        if self.page.own:
            # A page that prints a body's words is that piece's page: no rundown row tops it
            # up. The owner's first fill for it is the article's own pull quote (§13).
            #
            # Filling it from the rundown was tried and measured on 3 December: the pages this
            # paper leaves empty are composed by the page compositor (`flow/compose_page`), and
            # they are placed before the rundown exists, so the pool here is empty for them; the
            # one page it did fill (heavy, p14) took rows past the folio band and the plan's own
            # slack record disagreed with the reader's. The law stays, the plumbing is next.
            return
        widths, self.column_widths = self.column_widths, self._columns_of(self.run)
        try:
            self._fill_short_page(rows)
        finally:
            self.column_widths = widths

    def _stands_hollow(self, head_px: int, section: Section) -> bool:
        """Whether the page in hand is hollow enough that the next section should fill it.

        The page must already carry ink, stand emptier than the style's floor, and have room
        for the section's head plus its first lines: a heading dropped into a foot with no room
        for its own story is the "page of air" the sharing rule was measured against.

        A trailing room above `pour.max_trailing_slack_px` is a gap the reader sees, not air:
        the next section is pulled down to fill it even when the room is shorter than a full
        column. A room under the knob keeps the measured column-wide floor, so pages that end
        with a little air are not packed. The knob states the one number behind the choice.
        """
        if section.air or self.page.y <= self.top or self.page.air or not self.page.primitives:
            return False
        floor = float(self.style.labels.get("pour.fill_floor", "0") or 0)
        if self._air_share() <= floor:
            return False
        gap = self.style.tokens.spacing_px[2] * 2
        room = self.bottom - self.page.y - gap - head_px
        min_room = self.style.tokens.spacing_px[1] * 6
        if room < min_room:
            return False
        slack_px = self._air_share() * (self.bottom - self.top)
        max_slack = float(self.style.labels.get("pour.max_trailing_slack_px", "220") or 0)
        if max_slack and slack_px >= max_slack:
            return True
        return room >= (section.width_px or 0)

    def _fills_large_room(self, head_px: int) -> bool:
        """Whether the next section's head should stand in a large trailing room.

        The §7.5 rule moves a section whole when its head fits but its first lines do not, to
        keep a heading from opening a foot with no story under it. But a room above
        `pour.max_trailing_slack_px` is a gap the reader sees, not air: the head is placed in it
        (its lines run on) and the room is spent, rather than left empty. One knob states the
        line between a page that ends with air and one that ends with a gap.
        """
        slack_px = self._air_share() * (self.bottom - self.top)
        max_slack = float(self.style.labels.get("pour.max_trailing_slack_px", "220") or 0)
        if not max_slack or slack_px < max_slack:
            return False
        return self.page.y + self.style.tokens.spacing_px[2] * 2 + head_px <= self.bottom

    def _share_hollow(self, section: Section) -> None:
        """Let this section continue on the hollow page in hand, and say so.""" ""
        self.page.fit.append(
            {
                "step": 5,
                "code": "layout.page_shared",
                "params": {
                    "slack_px": int(self._air_share() * (self.bottom - self.top)),
                    "section": str(section.section_id or section.name),
                },
            }
        )

    def _air_share(self) -> float:
        """How much of the page's box stands empty under its last part, as a share."""
        deepest = max((part.y_px + part.h_px for part in self.page.primitives), default=self.top)
        box = max(self.bottom - self.top, 1)
        return max(0.0, (self.bottom - deepest) / box)

    def _fill_short_page(self, rows: list[Item]) -> None:
        """The rule, the group's name and count, and as many rows as the room holds."""
        space = self.style.tokens.spacing_px[2]
        for count in range(min(len(rows), FILLER_MAX_ROWS), 0, -1):
            head = self._group_head(self.last_group)(count)
            top = self.page.y + space * 2 + head.height_px
            room = self.bottom - top
            if room < FILLER_MIN_ROOM_PX:
                continue
            placed = self._level(tuple(rows[:count]), 0, room)
            if placed is None:
                continue
            self.page.primitives.append(rule_primitive(self.frame, self.page.y + space))
            self.page.primitives.extend(
                head_primitives(head.parts, self.frame, self.page.y + space * 2)
            )
            self.page.y = top
            before = self._air_share()
            self._write(placed)
            del rows[:count]
            self.page.fit.append(
                {
                    "step": 5,
                    "code": "layout.page_filled",
                    "params": {"slack_px": int(before * (self.bottom - self.top)), "rows": count},
                }
            )
            return

    # --- the pieces the pour needs ---------------------------------------------------
    def _mark(self) -> _Mark:
        """Where the pour stands, so a head that prints nothing under it can be taken back."""
        page = self.page
        return _Mark(
            pages=len(self.pages),
            y=page.y,
            primitives=len(page.primitives),
            feats=len(page.feats),
            rids=len(page.rids),
            notes=len(page.notes),
            finding=page.finding,
        )

    def _roll_back(self, mark: _Mark) -> bool:
        """A head that printed nothing under it goes to the next page with its section."""
        if mark.pages != len(self.pages) or mark.y == self.top:
            return False
        if len(self.page.primitives) <= mark.primitives:
            return False
        if self.page.grow is not None and self.page.grow.head_from >= mark.primitives:
            self.page.grow = None
        del self.page.primitives[mark.primitives :]
        # What the head claimed about its page goes with it: a feature, row or note the page
        # no longer prints must not be named on it. A page that kept the claim printed the
        # number the content section never printed, which is the refs bug of 15 November.
        del self.page.feats[mark.feats :]
        del self.page.rids[mark.rids :]
        del self.page.notes[mark.notes :]
        self.page.finding = mark.finding
        self.page.y = mark.y
        self.close_page()
        self.page = _PageState(n=len(self.pages) + self.offset + 1, y=self.top)
        return True

    def _begin(self, section: Section) -> None:
        """The rule over the section, then its head, across the columns."""
        if self.page.y > self.top:
            self.page.y += self.style.tokens.spacing_px[2]
            self.page.primitives.append(
                rule_primitive(self.frame, self.page.y - self.style.tokens.spacing_px[2])
            )
            self.page.y += self.style.tokens.spacing_px[2]
        # A head taller than the page is sliced across pages, whatever the section is: a lead's
        # ruptured head was the only one allowed to split, so an oversized exhibit head (a suite
        # of three stories set for a phone column) printed whole and ran 73 px into the folio.
        continued = bool(section.head) and height_of(section.head) > self.bottom - self.top
        if section.head:
            if continued:
                self._continued_head(section)
            else:
                start = len(self.page.primitives)
                self.page.primitives.extend(head_primitives(section.head, self.frame, self.page.y))
                self._record_grow(section.head, start, self.page.y)
                self._limit(section.head)
                self.page.y += height_of(section.head)
            if section.head_below_px and (section.items or section.groups):
                # `flow.js`'s head `below`: the body does not start against the head. The gap
                # is air, not ink: it may never spend the room the stream needs. A measured
                # lead head can end within a line of a phone's foot, so keep one line under it
                # instead of pushing the first body line into the folio.
                room = max(0, self.bottom - self.page.y - self.style.tokens.spacing_px[2])
                self.page.y += min(section.head_below_px, room)
        self.page.section = self.page.section or section.section_id
        # A feature a section's *head* prints is counted here, because a head is not a column
        # item and the collector never sees it. A section with no head stamps nothing: its
        # items carry their own feature, and a mixed stream's later features belong on the
        # page they print on, not on the page their section began (`flow.js`'s `feat(x.f)`
        # runs per item placed, and `_collect` is that).
        if section.head and not continued:
            for item_id in section.features:
                if item_id not in self.page.feats:
                    self.page.feats.append(item_id)
        # The rids are not stamped here: a rundown row counts on the page it prints on, which
        # `_collect` records. Stamping the section's rows at its head put every row of a
        # rundown that runs onto a further page on its first page, and the contents printed
        # numbers a reader could not turn to (`check.mjs`'s refs row).
        self.page.label = self.page.label or section.label

    def _continued_head(self, section: Section) -> None:
        """Write the exceptional oversized lead, without interleaving rundown filler."""
        for index, (parts, height) in enumerate(
            head_pages(section.head, self.bottom - self.page.y, self.bottom - self.top)
        ):
            if index:
                run, self.run = self.run, None
                try:
                    self.close_page()
                finally:
                    self.run = run
                self.page = _PageState(n=len(self.pages) + self.offset + 1, y=self.top)
            self.page.section = section.section_id
            self.page.label = section.label
            if index == 0:
                self.page.feats.extend(
                    one for one in section.features if one not in self.page.feats
                )
            self.page.primitives.extend(head_primitives(parts, self.frame, self.page.y))
            self._limit(parts)
            self.page.y += height

    def _columns_at(self, top: int, height: int) -> list[tuple[int, int]]:
        x = self.frame.margin_left_px
        columns: list[tuple[int, int]] = []
        for width in self.column_widths:
            columns.append((x, min(width, height)))
            x += width + self.frame.gutter_px
        return columns

    def _fill(self, items: Sequence[Item], start: int, height: int, moves: list[str]) -> _Taken:
        """Fill both columns of the page from `start`, within `height`."""
        return self._take(items, start, height)

    def _take(self, items: Sequence[Item], start: int, height: int) -> _Taken:
        pending = list(items[: own_end(items, start, self.page.own)])
        placed: list[list[Item]] = []
        index = start
        for column in range(len(self.column_widths)):
            fill = fill_column(pending, index, height, loose=column == 0)
            index = fill.next_index
            placed.append(list(fill.items))
            pending[index:index] = list(fill.held)
            if fill.held:
                continue
        return _Taken(placed, index, sum(1 for column in placed for _ in column))

    def _level(self, items: Sequence[Item], start: int, limit: int) -> _Taken | None:
        """Make the two columns a stream ends in level: find a height both fit under."""
        end = own_end(items, start, self.page.own)
        taken = self._take(items, start, limit)
        if taken.end < end:
            return None
        rest = sum(item.height_px for item in items[start : taken.end])
        # flow.js starts at `up12(rest / 2 - 24)`; measured on reading, the tighter first try
        # only made our pages denser (p4 then carried the next feature too) and moved no page
        # count, so the difference lives elsewhere. The faithful start is still worth trying
        # with the lead's head gap fixed.
        height = max(self.style.tokens.spacing_px[1], rest // max(len(self.column_widths), 1))
        while height < limit:
            candidate = self._take(items, start, height)
            if candidate.end >= end:
                return candidate
            height += self.style.tokens.spacing_px[1]
        return taken

    def _limit(self, parts: Sequence[Part]) -> None:
        """A page names the first limit its words met, and keeps the first it named.
        A word wider than the column is cut at the measure (page kit §3): the reader sees a
        line broken inside a word and asks why, and `Page.finding` is where the page answers.
        One reason per page, so the first stands for the rest; `Page.finding` is one field.
        """
        if self.page.finding is not None:
            return
        for part in parts:
            if part.finding is not None:
                self.page.finding = part.finding
                return

    def _write(self, taken: _Taken, *, room_px: int = 0) -> None:
        """Write what a fill took as one column of primitives per column.

        `room_px` is the room the page had when it took the items: a column shorter than
        that spreads what is left between its gaps (§7.5 step 1, `_share_gaps`). A fill
        that makes the two columns level passes none, because `flow.js` passes 0 there.
        """
        x = self.frame.margin_left_px
        deepest = self.page.y
        for number, (column, width) in enumerate(
            zip(taken.placed, self.column_widths, strict=True), start=1
        ):
            column, shared = share_gaps(column, room_px, share_px(self.style), number)
            if shared is not None:
                self.page.fit.append(shared)
            primitives, bottom = column_primitives(
                list(column),
                x,
                self.page.y,
                width,
                trim=(self.frame.width_px, self.frame.height_px),
            )
            self.page.primitives.extend(primitives)
            deepest = max(deepest, bottom)
            self._collect(column)
            x += width + self.frame.gutter_px
        self.page.y = deepest

    def _collect(self, column: Sequence[Item]) -> None:
        """What a column prints: its items, their notes, and the rundown rows."""
        for item in column:
            if item.finding is not None and self.page.finding is None:
                self.page.finding = item.finding
            self._limit(item.parts)
            if (item.group_id or "").startswith(compose_page.PAGE_GROUP):
                # One composed page is one item that prints many items: its rows are the
                # page's rids, so the contents prints the desk's page and the every-item-once
                # guard sees each row once (`_rundown_row_id` reads a single-item row).
                for part in item.parts:
                    if part.item_id and part.item_id not in self.page.rids:
                        self.page.rids.append(part.item_id)
                continue
            owner = _feature_printed(item)
            if owner is not None:
                if owner not in self.page.feats:
                    self.page.feats.append(owner)
                if self.run is not None:
                    self.last_group = self.run.feature_groups.get(owner, self.last_group)
            if (item.group_id or "").startswith("body:"):
                # This page now prints a body's words, so it belongs to that piece (§13).
                self.page.own = item.item_id or self.page.own
            if item.note_n is not None and item.note_n not in self.page.notes:
                self.page.notes.append(item.note_n)
            row = _rundown_row_id(item)
            if row is not None and row not in self.page.rids:
                self.page.rids.append(row)


#: Items that may not open a page: the ones that fill a page the reading already made.
FILL_ONLY_GROUPS = ("pull:", "tail")


def _fills_never_starts(item: Item) -> bool:
    """Whether this item fills a page rather than making one."""
    return (item.group_id or "").startswith(FILL_ONLY_GROUPS)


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

    `reserve_px` is the room the end panel needs: it is held back on the pages of the last
    section, so the edition can close on them (§7.6).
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
            desk=desk_of.get(page.section or "", ""),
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
