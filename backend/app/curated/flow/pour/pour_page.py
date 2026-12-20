"""The pour's page: the page in hand, its close, and the rundown rows that fill a shortfall.

`pour.py`'s `_Pour` carries the session state; this mixin is the part that owns the
page itself — opening and closing it (`flow.js`'s `close()`), the picture that takes
the room a page leaves (§7.5 step 2), and `flow.js`'s `filler()`: the rundown rows a
page that falls short starts of its own group (§7.4 step 6).
"""

from __future__ import annotations

from collections.abc import Sequence

from .. import plate
from ..block_parts import Part
from ..columns import Item
from ..placement_errors import FlowError
from ..page_primitives import head_primitives, rule_primitive
from .pour_state import (
    FILLER_MAX_ROWS,
    FILLER_MIN_ROOM_PX,
    _Mark,
    _PageState,
    _PourState,
)


class _PourPage(_PourState):
    """The page a pour has in hand: its open, its close, and what fills it short."""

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

    def _air_share(self) -> float:
        """How much of the page's box stands empty under its last part, as a share."""
        deepest = max((part.y_px + part.h_px for part in self.page.primitives), default=self.top)
        box = max(self.bottom - self.top, 1)
        return max(0.0, (self.bottom - deepest) / box)
