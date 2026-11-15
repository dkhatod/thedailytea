"""The pour: every section of the edition, placed page by page as `flow.js` places them.

Page kit §7.2 gives the procedure: a section's head cannot break, its stream fills the
first column to the foot of the page, then the second, then the first column of the next
page; where a stream ends, its two columns are made level; a rule separates two sections
on one page. Page kit §7.5 gives the five moves that close a short page, in order.

This module is the port of `flow.js`'s `place()`: the same steps, in the same order, with
the browser's measurement replaced by the parts the block renderer set. It chooses no
number: the page's slack, the moves, the scale step and the end panel's room all come from
the style.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import BlockRef, Page, Primitive
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .blocks import Part
from .columns import Item, fill_column
from .errors import FlowError
from .plan import Edition
from .sections import Section
from .write import column_primitives, head_primitives, label_primitive


@dataclass
class _PageState:
    """One page while it is being filled."""

    n: int
    y: int
    primitives: list[Primitive] = field(default_factory=list)
    feats: list[str] = field(default_factory=list)
    rids: list[str] = field(default_factory=list)
    notes: list[int] = field(default_factory=list)
    section: str = ""
    label: str = ""
    stock: bool = False
    air: bool = False
    continued_from: int | None = None
    continued_on: int | None = None
    slack: int = 0
    fit: list = field(default_factory=list)
    finding: Reason | None = None
    closed: bool = False


@dataclass(frozen=True)
class Poured:
    """What a pour gives back: the pages, and the room the last one leaves."""

    pages: list[Page]
    end_room_px: int


#: Pages a pour may make for each item, beyond a fixed allowance. No real edition comes near
#: it: the bound exists so a rule that loops refuses at once instead of eating the host's memory.
PAGES_PER_ITEM = 4
PAGES_ALLOWANCE = 20


def page_bound(*, items: int) -> int:
    """The most pages a pour of `items` column items may make before it refuses."""
    return PAGES_ALLOWANCE + PAGES_PER_ITEM * items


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
    ) -> None:
        self.max_pages = max_pages
        self.style = style
        self.frame = frame
        self.cuts = cuts
        self.edition = edition
        self.offset = offset
        self.reserve = reserve_px
        self.top = frame.margin_top_px
        self.bottom = frame.height_px - frame.margin_bottom_px
        self.column_widths = list(frame.columns_px)
        self.pages: list[_PageState] = []
        self.page = _PageState(n=offset + 1, y=self.top)

    # --- the page -----------------------------------------------------------------
    def open_page(self, *, stock: bool = False, air: bool = False, section: str = "") -> None:
        """Start a new page. The first one is already open."""
        if self.page.primitives or self.page.y > self.top:
            self.close_page()
            self.page = _PageState(n=len(self.pages) + self.offset + 1, y=self.top)
        self.page.stock = stock
        self.page.air = air
        if section:
            self.page.section = section

    def close_page(self) -> None:
        """Finish the page in hand: its slack, its fit record, and the number it runs to."""
        if self.page.closed:
            return
        self.page.closed = True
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
    def section(self, section: Section, *, last: bool = False) -> None:
        """Place one section: its head, then its stream, page by page.

        `last` is the section the edition ends with: the room kept for the end panel stands
        on its pages, so the panel has somewhere to close the edition (§7.6).
        """
        items = list(section.items)
        head = list(section.head)
        if not items and not head:
            return
        starts_fresh = section.starts_page
        head_height = _stack(head)
        reserve = self.reserve if last else 0
        mark = self._mark()
        if starts_fresh:
            self.open_page(stock=section.stock, air=section.stock, section=section.section_id)
        elif self.page.y > self.top and (
            self.page.y + self.style.tokens.spacing_px[2] * 2 + head_height + 96 > self.bottom
        ):
            # §7.5: a section whose head fits but whose first lines do not moves whole.
            self.close_page()
            self.page = _PageState(n=len(self.pages) + self.offset + 1, y=self.top)
        fresh = self.page.y == self.top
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
                index = len(items)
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
                if self._roll_back(mark):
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
                # An item taller than a page prints anyway, and the page records it: a flow
                # may not lose a word (page kit §7.3, flow.js's "taller than the page").
                self.page.finding = Reason(
                    kind="limit",
                    code="fit.item_taller_than_page",
                    params={"item_px": items[index].height_px, "page_px": self.bottom - self.top},
                )
                taken = _Taken([[items[index]]], index + 1, 1)
            self._write(taken)
            fresh = False
            index = taken.end
            while index < len(items) and items[index].kind == "gap":
                index += 1
            if index < len(items):
                from_page = len(self.pages) + self.offset + 1
                self.close_page()
                self.page = _PageState(n=from_page + 1, y=self.top)
                self.page.primitives.append(
                    label_primitive(
                        self.style,
                        self.cuts,
                        "continue.from",
                        from_page,
                        self.frame,
                        x_px=self.frame.margin_left_px,
                        y_px=self.top,
                        w_px=self.frame.content_px,
                    )
                )
                self.page.y = self.top + self.frame.line_px
                fresh = True
                mark = self._mark()
        # The page stays open: the next section prints under this one after a rule (§7.2).
        # `flow.js` closes a page only for a head that must move, an item taller than the
        # page, a continuation and the end panel.

    # --- the pieces the pour needs ---------------------------------------------------
    def _mark(self) -> tuple[int, int, int]:
        return len(self.pages), self.page.y, len(self.page.primitives)

    def _roll_back(self, mark: tuple[int, int, int]) -> bool:
        """A head that printed nothing under it goes to the next page with its section."""
        pages, y, primitives = mark
        if pages != len(self.pages) or y == self.top:
            return False
        if len(self.page.primitives) <= primitives:
            return False
        del self.page.primitives[primitives:]
        self.page.y = y
        self.close_page()
        self.page = _PageState(n=len(self.pages) + self.offset + 1, y=self.top)
        return True

    def _begin(self, section: Section) -> None:
        """The rule over the section, then its head, across the columns."""
        if self.page.y > self.top:
            self.page.y += self.style.tokens.spacing_px[2]
            self.page.primitives.append(
                _rule_primitive(self.frame, self.page.y - self.style.tokens.spacing_px[2])
            )
            self.page.y += self.style.tokens.spacing_px[2]
        if section.head:
            self.page.primitives.extend(head_primitives(section.head, self.frame, self.page.y))
            self.page.y += _stack(section.head)
        self.page.section = self.page.section or section.section_id
        for item_id in section.features:
            if item_id not in self.page.feats:
                self.page.feats.append(item_id)
        for item_id in section.rids:
            if item_id not in self.page.rids:
                self.page.rids.append(item_id)
        self.page.label = self.page.label or section.label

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
        pending = list(items)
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
        taken = self._take(items, start, limit)
        if taken.end < len(items):
            return None
        rest = sum(item.height_px for item in items[start : taken.end])
        height = max(self.style.tokens.spacing_px[1], rest // max(len(self.column_widths), 1))
        while height < limit:
            candidate = self._take(items, start, height)
            if candidate.end >= len(items):
                return candidate
            height += self.style.tokens.spacing_px[1]
        return taken

    def _write(self, taken: _Taken) -> None:
        """Write what a fill took as one column of primitives per column."""
        x = self.frame.margin_left_px
        deepest = self.page.y
        for column, width in zip(taken.placed, self.column_widths, strict=True):
            primitives, bottom = column_primitives(list(column), x, self.page.y, width)
            self.page.primitives.extend(primitives)
            deepest = max(deepest, bottom)
            self._collect(column)
            x += width + self.frame.gutter_px
        self.page.y = deepest

    def _collect(self, column: Sequence[Item]) -> None:
        """What a column prints: its items, their notes, and the rundown rows."""
        for item in column:
            group = item.group_id or ""
            printed = item.item_id and item.note_n is None
            feats = self.page.feats
            if (
                printed
                and item.item_id is not None
                and group.startswith(("body:", "preview:", "notice:", "pairing:"))
                and item.item_id not in feats
            ):
                feats.append(item.item_id)
            if item.note_n is not None and item.note_n not in self.page.notes:
                self.page.notes.append(item.note_n)
            group = item.group_id or ""
            if group.startswith("rundown:") and item.item_id and item.item_id not in self.page.rids:
                self.page.rids.append(item.item_id)


@dataclass(frozen=True)
class _Taken:
    """What one page's columns took: the items, where the pour stands, and how many."""

    placed: list[list[Item]]
    end: int
    items_placed: int


def _stack(parts: Sequence[Part]) -> int:
    """A stacked run of parts' height, with the glue the style puts between them."""
    return sum(part.glue_px + part.height_px for part in parts)


def _rule_primitive(frame: Frame, y_px: int) -> Primitive:
    """The rule between two sections on one page (§7.2)."""
    return Primitive(
        type="rule",
        x_px=frame.margin_left_px,
        y_px=y_px,
        w_px=frame.content_px,
        h_px=1,
        role="rule",
    )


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
        else page_bound(items=sum(len(section.items) for section in sections))
    )
    state = _Pour(
        style=style,
        frame=frame,
        cuts=cuts,
        edition=edition,
        offset=offset,
        reserve_px=reserve_px,
        max_pages=bound,
    )
    last = len(sections) - 1
    for index, section in enumerate(sections):
        state.section(section, last=index == last)
    state.close_page()
    pages = [
        Page(
            n=page.n,
            role="body",
            section=page.section,
            stock=page.stock,
            air=page.air,
            slack_px=page.slack,
            primitives=page.primitives,
            fit=page.fit,
            finding=page.finding,
            blocks=_blocks_on(page.primitives, edition.item_id),
            feats=page.feats,
            rids=page.rids,
            continued_from=page.continued_from,
            continued_on=page.continued_on,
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
    return Poured(pages=pages, end_room_px=room)


def _blocks_on(primitives: Sequence[Primitive], item_id: str) -> list[BlockRef]:
    """The block groups this page prints, each with its part of the whole (contract §2.2)."""
    return [
        BlockRef(
            group_id=primitive.group_id or f"{item_id}:{primitive.block_index}",
            item_id=item_id,
            part=1,
            of_parts=1,
        )
        for primitive in primitives
        if primitive.block_index is not None and primitive.line_index == 0
    ]
