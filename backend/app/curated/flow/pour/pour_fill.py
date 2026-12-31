"""The pour's fill: the two columns of a page, taken level, written as primitives.

`pour.py`'s `_Pour` carries the session state; this mixin is the column engine
under the placement rule: how a fill takes what fits in both columns (§7.3),
how a stream's two columns are made level, and what a column prints once the
page writes it.
"""

from __future__ import annotations

from collections.abc import Sequence

from .. import compose_page
from ..block_parts import Part
from ..columns import Item, fill_column, spans_columns
from ..measure.fits import share_gaps, share_px
from ..page_primitives import column_primitives, outer_edges
from .pour_membership import _feature_printed, _rundown_row_id, own_end
from .pour_state import _PourState, _Taken


class _PourFill(_PourState):
    """The column engine: take, level, write, and what each column printed."""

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
            # A spanning item ends the fill: columns take only what stands before
            # it, and the pour writes it as a band of its own (`_place`).
            span_at = next(
                (
                    at
                    for at in range(index, len(pending))
                    if spans_columns(pending[at], self.column_widths)
                ),
                len(pending),
            )
            fill = fill_column(pending[:span_at], index, height, loose=column == 0)
            index = fill.next_index
            placed.append(list(fill.items))
            pending[index:index] = list(fill.held)
            if index < len(pending) and spans_columns(pending[index], self.column_widths):
                break
            if fill.held:
                continue
        placed.extend([] for _ in range(len(self.column_widths) - len(placed)))
        return _Taken(placed, index, sum(1 for column in placed for _ in column))

    def _level(self, items: Sequence[Item], start: int, limit: int) -> _Taken | None:
        """Make the two columns a stream ends in level: find a height both fit under."""
        end = own_end(items, start, self.page.own)
        while end > start and items[end - 1].kind == "gap":
            end -= 1
        taken = self._take(items, start, limit)
        if taken.end < end:
            return None
        rest = sum(item.height_px for item in items[start:end])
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
                outer=outer_edges(number, len(taken.placed)),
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
