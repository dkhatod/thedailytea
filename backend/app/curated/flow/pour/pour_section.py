"""The pour's section: one section placed, its head, its stream, page by page.

`pour.py`'s `_Pour` carries the session state; this mixin is the placement rule
itself (page kit §7.2, §7.5, §7.6): a section's head stays whole except an
oversized lead, its stream fills the columns to the foot, the rundown's rows
are built now, and a listing reaches the material for whole days into the room
its last page leaves.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from app.curated.contracts.common import Reason

from .. import paging
from ..block_parts import Part
from ..column_items import gap
from ..columns import Item, need, spans_columns
from ..crown import CrownedFiller
from ..head_split import head_pages
from ..measure.block_layout import height_of
from ..page_primitives import head_primitives, rule_primitive
from ..placement_errors import FlowError
from ..section_types import Section
from ..tempo import TEMPO_YIELD, held_over
from .pour_membership import _rows_left, own_end
from .pour_state import _PageState, _PourState, _Taken

#: The room the style says a reader notices: above this many pixels an empty foot is a gap
#: and not air (page kit §7.5). The style's `pour.max_trailing_slack_px` owns the number and
#: the critic's `room` rule reads the same label; this is only the fallback for a style that
#: states none, and `tests/test_curated_critic_space.py` holds it to the data.
ROOM_FLOOR_PX = 220


class _PourSection(_PourState):
    """One section's placement: its material, its head, and its stream, page by page."""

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
                self.page.desk_id = section.desk_id or ""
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
            # stands in it and the lines run on (`_fills_large_room`, the parameter).
            self.close_page()
            self.page = self._continued_page(section)
        fresh = self.page.y == self.top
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
        self._begin(section, first.height_px if first is not None else 0)
        section_start = self.page.n
        index = 0
        while index < len(items):
            while index < len(items) and items[index].kind == "gap":
                index += 1
            if index >= len(items):
                break
            if (
                self.page.n != section_start
                and self.page.y == self.top
                and not self.page.primitives
                and items[index].height_px
                <= self.bottom - self.top - _continuation_advance(self.frame, self.style)
                and _is_continuation(self.pages[-1] if self.pages else None, items[index])
            ):
                self.page.y = _continuation_mark(self, section, from_page=section_start)
            if spans_columns(items[index], self.column_widths):
                # A spanning picture (the beat leaf at the content width) prints as
                # a band in the room the text run leaves, never inside a column: at
                # the content's left edge, its own measured width — in the second
                # column it would run past the trim (`beat/stream` inline leaf).
                # Too tall for the room left, it takes the next page's top.
                if (
                    items[index].height_px > self.bottom - self.page.y
                    and self.page.y > self.top
                    and _page_has_content(self.page)
                ):
                    self.close_page()
                    self.page = self._continued_page(section)
                    fresh = True
                    mark = self._mark()
                    continue
                band = max(part.w_px for part in items[index].parts)
                widths, self.column_widths = self.column_widths, [band]
                try:
                    self._write(_Taken([[items[index]]], index + 1, 1))
                finally:
                    self.column_widths = widths
                index += 1
                fresh = False
                continue
            available = self.bottom - self.page.y
            finishes = own_end(items, index, self.page.own) >= len(items)
            limit = available - (reserve if finishes else 0)
            filled = (
                self._level(items, index, limit)
                if limit >= self.style.tokens.spacing_px[1]
                else None
            )
            if filled is not None:
                self._write(filled)
                index = filled.end
                while index < len(items) and items[index].kind == "gap":
                    index += 1
                if index < len(items):
                    self.close_page()
                    self.page = self._continued_page(section)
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
                    self.page = self._continued_page(section)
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
                if self.page.y > self.top and (not fresh or _page_has_content(self.page)):
                    self.close_page()
                    self.page = self._continued_page(section)
                    if not fresh:
                        self._begin(section, first.height_px if first is not None else 0)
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
                self.page = self._continued_page(section, n=from_page + 1)
                fresh = True
                mark = self._mark()
        self._reach(section, reserve)
        # The page stays open: the next section prints under this one after a rule (§7.2).
        # `flow.js` closes a page only for a head that must move, an item taller than the
        # page, a continuation and the end panel.
        return None

    def _continued_page(self, section: Section, *, n: int | None = None) -> _PageState:
        """A page the section runs onto: it states the same section, desk and label."""
        return _PageState(
            n=len(self.pages) + self.offset + 1 if n is None else n,
            y=self.top,
            section=section.section_id,
            desk_id=section.desk_id or "",
            label=section.label,
        )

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
            if room < self.style.tokens.spacing_px[1]:
                break
            taken = self._level(day, 0, room)
            cut = taken is None
            if taken is None:
                # The day does not fit whole. The paper may cut it at the foot
                # (`listing.reach.partial`): its head and the rows that fit print, the rest stays
                # in More. The cut must land on a row, never on the head alone.
                taken = self._take(day, 0, room) if self._reach_cuts() else None
                if taken is None or not taken.end or not day[taken.end - 1].item_id:
                    break
            self._write(taken)
            days += 1
            rows += len({item.item_id for item in day[: taken.end] if item.item_id})
            if cut:
                break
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

    def _reach_cuts(self) -> bool:
        """Whether a reaching listing may cut its last day at the foot (a style row)."""
        return self.style.labels.get("listing.reach.partial", "no") == "yes"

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

    def _stands_hollow(self, head_px: int, section: Section) -> bool:
        """Whether the page in hand is hollow enough that the next section should fill it.

        The page must already carry ink, stand emptier than the style's floor, and have room
        for the section's head plus its first lines: a heading dropped into a foot with no room
        for its own story is the "page of air" the sharing rule was measured against.

        A trailing room above `pour.max_trailing_slack_px` is a gap the reader sees, not air:
        the next section is pulled down to fill it even when the room is shorter than a full
        column. A room under the parameter keeps the measured column-wide floor, so pages that end
        with a little air are not packed. The parameter states the one number behind the choice.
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
        max_slack = float(
            self.style.labels.get("pour.max_trailing_slack_px", str(ROOM_FLOOR_PX)) or 0
        )
        if max_slack and slack_px >= max_slack:
            return True
        return room >= (section.width_px or 0)

    def _fills_large_room(self, head_px: int) -> bool:
        """Whether the next section's head should stand in a large trailing room.

        The §7.5 rule moves a section whole when its head fits but its first lines do not, to
        keep a heading from opening a foot with no story under it. But a room above
        `pour.max_trailing_slack_px` is a gap the reader sees, not air: the head is placed in it
        (its lines run on) and the room is spent, rather than left empty. One parameter states the
        line between a page that ends with air and one that ends with a gap.
        """
        slack_px = self._air_share() * (self.bottom - self.top)
        max_slack = float(
            self.style.labels.get("pour.max_trailing_slack_px", str(ROOM_FLOOR_PX)) or 0
        )
        if not max_slack or slack_px < max_slack:
            return False
        return self.page.y + self.style.tokens.spacing_px[2] * 2 + head_px <= self.bottom

    def _share_hollow(self, section: Section) -> None:
        """Let this section continue on the hollow page in hand, and say so."""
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

    def _begin(self, section: Section, first_px: int = 0) -> None:
        """The rule over the section, then its head, across the columns."""
        if self.page.y > self.top:
            ruled = self.page.y
            self.page.y += self.style.tokens.spacing_px[2]
            # A page spent to its foot prints no rule: the section moves on, and the rule would
            # stand alone on this page, its pixel past the foot (GAP-75, live 16 Nov phone).
            if ruled + 1 <= self.bottom:
                self.page.primitives.append(rule_primitive(self.frame, ruled))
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
                room = max(0, self.bottom - self.page.y - self.style.tokens.spacing_px[2])
                below = min(section.head_below_px, room)
                if first_px:
                    below = min(below, max(0, self.bottom - self.page.y - first_px))
                self.page.y += below
        self.page.section = self.page.section or section.section_id
        self.page.desk_id = self.page.desk_id or (section.desk_id or "")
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
                self.page = self._continued_page(section)
            self.page.section = section.section_id
            self.page.desk_id = section.desk_id or ""
            self.page.label = section.label
            if index == 0:
                self.page.feats.extend(
                    one for one in section.features if one not in self.page.feats
                )
            self.page.primitives.extend(head_primitives(parts, self.frame, self.page.y))
            self._limit(parts)
            self.page.y += height


#: Items that may not open a page: the ones that fill a page the reading already made.
FILL_ONLY_GROUPS = ("pull:", "tail")


def _fills_never_starts(item: Item) -> bool:
    """Whether this item fills a page rather than making one."""
    return (item.group_id or "").startswith(FILL_ONLY_GROUPS)


def _page_has_content(page: _PageState) -> bool:
    return any((one.group_id or "") != "continuation:mark" for one in page.primitives)


def _is_continuation(previous: _PageState | None, item: Item) -> bool:
    """Whether this item continues a story whose body already printed on the page before."""
    key = (item.group_id or "").split(":")[0]
    if key not in ("body", "tail") or not item.item_id or previous is None:
        return False
    return any(
        one.item_id == item.item_id and (one.group_id or "").split(":")[0] in ("body", "tail")
        for one in previous.primitives
    )


def _continuation_advance(frame, style) -> int:
    base = style.types.get("head-label") or style.types["label"]
    spec = frame.type_scale.spec("head-label", base)
    size = round(spec.size_px or 12)
    return max(size + 2, 1) + style.tokens.spacing_px[0]


def _section_headline(head: Sequence[Part]) -> str:
    """The title the section's head already measured, as one line of words."""
    for part in head:
        if part.role == "title" and part.lines:
            return " ".join(" ".join(line.text for line in part.lines).split())
    return ""


def _continuation_mark(self, section: Section, *, from_page: int) -> int:
    """Print the continued story and its first page at the top of its next page."""
    from ..form_primitives import _lines, _text, _width
    from ..furniture.head import head_fits

    base = self.style.types.get("head-label") or self.style.types["label"]
    spec = self.frame.type_scale.spec("head-label", base)
    size = round(spec.size_px or 12)
    cut = spec.cut
    tracking = float(spec.tracking_px or 0)
    if self.page.n > from_page + 1:
        from_page = self.page.n - 1
    phrase = self.style.labels.get("continue.from", "Continued from page {n}").format(n=from_page)
    record = self.style.desk_row(section.desk_id) if section.desk_id else None
    prefix = (
        f"{record.name} · " if record is not None and not head_fits(self.style, self.frame) else ""
    )
    title = _section_headline(section.head)
    sep = " · "
    width = self.frame.content_px
    fixed = _width(prefix + phrase, cut, size, tracking)
    if title:
        fixed += _width(sep, cut, size, tracking)
    room = max(width - fixed, 20)
    shown = _lines(title, room, size, cut, tracking, limit=1, ellipsis=True) if title else []
    words = f"{prefix}{shown[0].text if shown else ''}{sep if shown else ''}{phrase}"
    lines = _lines(words, width, size, cut, tracking, limit=1, ellipsis=True)
    height = max(size + 2, 1)
    self.page.primitives.append(
        _text(
            "label",
            words,
            x=self.frame.margin_left_px,
            y=self.page.y,
            w=width,
            h=height,
            size=size,
            cut=cut,
            tone="soft",
            group="continuation:mark",
            lines=lines,
            tracking=tracking or None,
        )
    )
    return self.page.y + height + self.style.tokens.spacing_px[0]
