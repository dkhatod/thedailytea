"""The next story's opening, on the page that ended short: the producer (TASK-DK0341).

The page before a story opens is the page that ended short, and half a foot of white below a
story's last line is the room the next story's head was for. This module is the one place that
decides whether the room pays the opening, moves it, and states both halves of the move.

It is not part of `placement.py` because it is not a fact about one item: it is the **edition's**
decision about two adjacent placements, and `contract.build_intent`'s item loop is its only caller.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Final

from app.composition.intent import furniture
from app.composition.intent.geometry import PageBox
from app.composition.intent.placement import Placed
from app.composition.intent.placements import Page, Placement
from app.composition.intent.terms import Finding

__all__ = ["OPENING_LINES", "opening_join", "opening_price"]


#: The lines of the next story's opening a page must be able to take: its head and this many lines
#: of its first paragraph. One number for the producer that decides and the record that states it.
OPENING_LINES: Final[int] = 4


def opening_price(box: PageBox) -> float:
    """What the next story's opening costs a page: its head and `OPENING_LINES` lines of body.

    One author for the price: the producer decides with this number and `plan.step_for` states it,
    so a page never refuses an opening at one price and takes it at another (TASK-DK0341). The head
    is a display step, so its height is not the body's: two body lines is the bootstrap the
    paginator states elsewhere for a head before anything is measured.
    """
    return box.line_px * (2 + OPENING_LINES)


def block_px(unit: Placed, block: int | None) -> float:
    """What one block of this unit costs the page that prints it; 0.0 when it is not a body row."""
    if block is None:
        return 0.0
    return next((item.height for item in unit.printable if item.block == block), 0.0)


def opening_join(
    pages: list[Page],
    rows: list[Page],
    *,
    box: PageBox,
    previous: Placed,
    taken: Placed,
) -> tuple[Finding, ...]:
    """The next story's opening on the page before it, when the room pays it (TASK-DK0341).

    The page before a story opens is the page that ended short, and half a foot of white below a
    story's last line is the room the next story's head was for. `pages` is the edition so far and
    `rows` is the story about to print at page `len(pages) + 1`; this moves the story's **first
    run** — its opening — onto the page before it and states both halves of the move.

    **The share rule** (the owner's): the opening takes the room only when the page can still pay
    its own last block. A page that would be squeezed out of its own last line to make room for a
    neighbour is not a page that had a hole; it is a page that was full. The two numbers are the
    `own_last` block's height and the opening's price, and the refusal is `plan.step_for`'s record
    (`page.next-story-refused`, with what it needed, the room there was, the share and the story).

    The story still prints whole: what moves is its head and its first run, and the page it left
    states that it continues the piece whose head printed on the page before (`opens=False`).
    Nothing is re-paginated, so no other page's break moves.
    """
    if not pages or not rows:
        return ()
    receiving, giving = pages[-1], rows[0]
    span = giving.ranges[0] if giving.ranges else None
    if receiving.role == "close" or span is None:
        return ()
    moved = tuple(block for block in giving.blocks if span.start <= block < span.end)
    # A page the move would empty is not a page: the story keeps its own page one, and no page is
    # drawn and unaccounted (TASK-DK0341 failure class 9).
    if not moved or len(moved) >= len(giving.blocks):
        return ()
    if any(item.kind == "image" for item in taken.printable if item.block in moved):
        # A picture has a declared box and a floor, and a page that took it would own its height.
        # The opening is text: the head and the words, never the art (TASK-DK0339).
        return ()
    capacity = furniture.capacity_for(box, receiving.role, receiving.number)
    room = capacity - receiving.used_px
    needed = opening_price(box)
    own_last = block_px(previous, receiving.blocks[-1] if receiving.blocks else None)
    if room - needed < own_last:
        return ()
    moved_px = box.line_px * 2 + sum(block_px(taken, block) for block in moved)
    pages[-1] = replace(
        receiving,
        used_px=receiving.used_px + moved_px,
        extra=(
            *receiving.extra,
            Placement(
                item=giving.item,
                role="opening",
                used_px=moved_px,
                blocks=moved,
                ranges=(span,),
                passages=tuple(row for row in giving.passages if row.range.start == span.start),
                segment=giving.segment,
                opens=giving.opens,
                head=(giving.opens, giving.head),
            ),
        ),
    )
    rows[0] = replace(
        giving,
        used_px=max(0.0, giving.used_px - moved_px),
        blocks=tuple(block for block in giving.blocks if block not in moved),
        ranges=tuple(span_ for span_ in giving.ranges if span_.start != span.start),
        passages=tuple(row for row in giving.passages if row.range.start != span.start),
        opens=False,
        head=("", "", ""),
    )
    return (
        Finding(
            "page.opening-shared",
            {
                "page": receiving.number,
                "item": receiving.item,
                "next_item": giving.item,
                "blocks": list(moved),
                "used_px": round(moved_px, 1),
                "free_px": round(room, 1),
                "free_after_px": round(room - moved_px, 1),
                "share": round(room / capacity, 3) if capacity else 0.0,
                "why": "the foot could not carry its own story and could carry the next opening",
            },
        ),
        Finding(
            "page.opening-handed",
            {
                "page": giving.number,
                "item": giving.item,
                "to_page": receiving.number,
                "blocks": list(moved),
                "px": round(moved_px, 1),
                "why": "its head and opening lines print on the page before it; it prints whole",
            },
        ),
    )
