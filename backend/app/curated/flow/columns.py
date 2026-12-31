"""The column filler: what one column takes, and what it will not leave behind.

Page kit §7.3 states the rules in one table, and this module is that table applied.
A column fills from the top until the next item does not fit; an item that must keep
company (a heading keeps its first two lines) moves as a whole; a quote that does not
fit waits for the top of the next column while the text runs on past it. The rules
themselves — which item keeps what, and which may end a column — are the style's
`column_items`, so a second style fills by its own table and this file does not change.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from app.curated.contracts.common import BlockKind, Reason, Tone
from app.curated.contracts.page_plan import PrimitiveRole, TextLine

from .block_parts import Part

#: The kinds of thing a column holds. A gap is space; the rest print.
Kind = Literal["line", "heading", "quote", "box", "gap", "block"]


@dataclass(frozen=True)
class Item:
    """One thing a column may take, measured before the pour begins.

    A `line` is one line of a paragraph, so a paragraph can break between any two of
    its lines — that is what keeps pages full (page kit §7). `first_line` and
    `whole_block_lines` are how the filler knows a paragraph's first or last line.

    An item that cannot break (a heading, a quote, a notice card, a note) carries `parts`:
    the block renderer's measured pieces, which the page writes as one primitive each.
    `item_id`, `group_id` and `note_n` are what the page plan records about it, so the
    critic and the parity rig can name what a page prints.
    """

    kind: Kind
    height_px: int
    role: PrimitiveRole = "body"
    lines: tuple[TextLine, ...] = ()
    glyphs: tuple[Reason, ...] = ()
    """Characters this item's words had to substitute: the book merges them into one
    `typeset.glyph_missing` reason for the edition, so a paper never refuses for a glyph."""
    block_index: int | None = None
    block_kind: BlockKind | None = None
    """The body block kind these lines print (`code` is read as a sample, not as prose)."""
    first_line: int = 0
    whole_block_lines: int = 1
    keep_with: int = 0
    tie: bool = False
    cut: str = ""
    size_px: float = 0
    line_px: float = 0
    initial_lines: int | None = None
    """The drop cap this paragraph opens with, on its first line only (§2.1, the opener row)."""
    initial_text: str | None = None
    """The drop cap's letter, carved out of the line so it takes its own box (NR1d)."""
    initial_w_px: int | None = None
    """The cap's measured width at its drawn size, which the first lines indent past."""
    initial_font_px: float | None = None
    """The cap's drawn size, from the face's cap-height metric (NR1d item 0b)."""
    tone: Tone = "ink"
    parts: tuple[Part, ...] = ()
    item_id: str | None = None
    group_id: str | None = None
    note_n: int | None = None
    end_mark: object | None = None
    """The story's end mark on this item's last line (`contracts.page_plan.EndMark`), or None."""
    finding: Reason | None = None
    """A limit this item met before it was placed (a body kind the style cannot set): the page
    that prints it records it, so the reason reaches the plan and the critic."""


@dataclass(frozen=True)
class Fill:
    """What one column took, where the pour stands, and what it held back for later."""

    items: tuple[Item, ...]
    next_index: int
    used_px: int
    held: tuple[Item, ...] = ()


def spans_columns(item: Item, widths: Sequence[int]) -> bool:
    """Whether an item is measured wider than every column it would pour into.

    A negotiated spanning picture (the beat leaf re-measures a body picture at the
    content width, `flow/beat/stream`) spans the columns: no column may take it, so
    the fill stops before it and the pour writes it as a band at the content's left
    edge. One column cannot be spanned, and an item within the widest column is the
    ordinary column item it always was.
    """
    return len(widths) > 1 and any(part.w_px > max(widths) for part in item.parts)


def need(items: Sequence[Item], index: int, *, loose: bool = False) -> int:
    """The height this item needs here, counting what it must keep in the same column.

    `loose` is a column that may take the item on its own: in the first column of a page a
    note's `tie` is dropped, so the last two lines of a feature stay where they are and the
    notes open the second column beside them (page kit §7.3). In the second column the tie
    binds, so the notes never open a page alone.
    """
    item = items[index]
    if item.kind == "gap":
        return 0
    if not item.keep_with or (item.tie and loose):
        return _orphan_need(item)
    total = item.height_px
    left = item.keep_with
    following = index + 1
    while following < len(items) and left > 0:
        following_item = items[following]
        total += following_item.height_px
        if following_item.kind != "gap":
            left -= 1
            if not (following_item.tie and loose):
                left = max(left, following_item.keep_with)
        following += 1
    last = following - 1
    if last > index and items[last].kind == "line":
        total += _orphan_need(items[last]) - items[last].height_px
    return total


def _orphan_need(item: Item) -> int:
    """Page kit §7.3: never one line of a paragraph alone at a foot or at a top."""
    if item.kind != "line":
        return item.height_px
    remaining = item.whole_block_lines - item.first_line
    if item.first_line == 0:
        return (remaining if remaining <= 3 else 2) * item.height_px
    return (2 if remaining == 2 else 1) * item.height_px


def fill_column(items: Sequence[Item], start: int, height_px: int, *, loose: bool = False) -> Fill:
    """Fill one column from `items[start]` within `height_px`, first fit."""
    placed: list[Item] = []
    held: list[Item] = []
    used = 0
    index = start
    while index < len(items):
        item = items[index]
        if item.kind == "gap":
            if not placed:
                index += 1
                continue
            following = _after_gaps(items, index)
            if following >= len(items):
                break
            lead = sum(gap.height_px for gap in items[index:following])
            if used + lead + need(items, following, loose=loose) > height_px:
                if (
                    not placed
                    and items[following].height_px <= height_px
                    and items[following].keep_with
                ):
                    # The item itself fits an empty column even though its keep-with chain
                    # does not: it prints here and the chain follows in the next column.
                    placed.append(items[following])
                    used += items[following].height_px
                    index = following + 1
                    continue
                if items[following].kind != "quote":
                    break
                held.append(items[following])
                index = following + 1
                continue
            placed.extend(items[index:following])
            used += lead
            placed.append(items[following])
            used += items[following].height_px
            index = following + 1
            continue
        if used + need(items, index, loose=loose) > height_px:
            if item.kind == "quote" and placed:
                held.append(item)
                index += 1
                continue
            if not placed and item.height_px <= height_px and item.keep_with:
                # An item that must keep company, and fits an empty column, prints even when
                # the boxes it must keep with do not: the CHAIN was longer than the page, not
                # the item. Without this the pour reported `fit.item_taller_than_page` for an
                # 18 px item on a 684 px phone page and burned the page (live-2026-11-16-desks
                # p14; main had the same latent fault on fullstory-desks p3). A line's orphan
                # need is NOT this case: one line alone at a foot is the widow §7.3 refuses,
                # and an item taller than the column is still left to the pour.
                placed.append(item)
                used += item.height_px
                index += 1
                continue
            # Nothing is printed here. An item taller than the column does not fit this
            # column either, even when it is empty: the pour decides whether the page can
            # hold it, and says so when nothing can (page kit §7.3).
            break
        placed.append(item)
        used += item.height_px
        index += 1
    return Fill(tuple(placed), index, used, tuple(held))


def _after_gaps(items: Sequence[Item], index: int) -> int:
    """The index of the first item after the run of gaps that starts at `index`."""
    following = index
    while following < len(items) and items[following].kind == "gap":
        following += 1
    return following
