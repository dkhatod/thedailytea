"""The next story's opening, on the page that ended short: the producer (TASK-DK0341).

The page before a story opens is the page that ended short, and half a foot of white below a
story's last line is the room the next story's head was for. This module is the one place that
decides whether the room pays the opening, moves it, and states both halves of the move.

It is not part of `placement.py` because it is not a fact about one item: it is the **edition's**
decision about two adjacent placements, and `contract.build_intent`'s item loop is its only caller.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Final

from app.composition.intent import furniture
from app.composition.intent.devices import BlockRange
from app.composition.intent.geometry import PageBox
from app.composition.intent.placement import Placed
from app.composition.intent.placements import Page, Placement
from app.composition.intent.terms import Reason

__all__ = ["OPENING_LINES", "head_px", "opening_join", "opening_price"]


#: The lines of the next story's opening a page must be able to take: its head and this many lines
#: of its first paragraph. One number for the producer that decides and the record that states it.
OPENING_LINES: Final[int] = 4


def head_px(box: PageBox) -> float:
    """The head step's height: two body lines. The plan states it, so no reader invents 38px."""
    return box.line_px * 2


def opening_price(box: PageBox) -> float:
    """What the next story's opening costs a page: its head and `OPENING_LINES` lines of body.

    One author for the price: the producer decides with this number and `plan.step_for` states it,
    so a page never refuses an opening at one price and takes it at another (TASK-DK0341). The head
    is a display step, so its height is not the body's: two body lines is the bootstrap the
    paginator states elsewhere for a head before anything is measured.
    """
    return head_px(box) + box.line_px * OPENING_LINES


def block_px(unit: Placed, block: int | None) -> float:
    """What one block of this unit costs the page that prints it; 0.0 when it is not a body row."""
    if block is None:
        return 0.0
    return next((item.height for item in unit.printable if item.block == block), 0.0)


def part_px(
    unit: Placed,
    block: int | None,
    page: int | None,
    boxes: tuple[tuple[int, float, float], ...] = (),
) -> tuple[float, str]:
    """What the **part** of this block that prints on the page costs — not the whole block.

    Three prices, in the order a page states them, and the basis is returned with the number so a
    record can say which one it used:

    * `picture-drawn`: a picture prints at the box the page declares for it
      (`Page.picture_boxes`), so that box is the part that prints.
    * `paragraph-tail`: a paragraph the paginator continued prints its second half here, and the
      paginator's own record (`paragraph.continued.height_px`, the lines that printed before)
      states the half to subtract.
    * `whole`: anything else, where the block and the part are the same thing.

    Pricing the whole block charged page 13 for a plate it had already drawn, and refused an
    opening the page could pay: the phantom charge is the defect this function exists to remove
    (TASK-DK0341 turn D). The half-charge is the rule `split_at_boundaries` already applies.
    """
    whole = block_px(unit, block)
    if block is None:
        return 0.0, "whole"
    drawn = next((height for box_block, height, _w in boxes if box_block == block), None)
    if drawn is not None:
        return float(drawn), "picture-drawn"
    if page is None:
        return whole, "whole"
    said = next(
        (
            row.params
            for row in unit.findings
            if row.code == "paragraph.continued"
            and row.params.get("block") == block
            and row.params.get("to_page") == page
        ),
        None,
    )
    if said is None:
        return whole, "whole"
    return max(0.0, whole - float(said.get("height_px") or 0.0)), "paragraph-tail"


def opening_join(
    pages: list[Page],
    rows: list[Page],
    *,
    box: PageBox,
    previous: Placed,
    taken: Placed,
    pinned: frozenset[str] = frozenset(),
) -> None:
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
        return None
    receiving, giving = pages[-1], rows[0]
    span = giving.ranges[0] if giving.ranges else None
    if receiving.role == "close" or span is None:
        return None

    def decline(why: str, **params: Any) -> None:
        """The producer looked and passed. Stated on the **page**, not as a finding about the
        contract: this is not a defect (a deep page is not a hole), and a showcase page that
        carries nothing must still say what the day had instead (`movement_for`, turn C).

        The record is the whole decision in one place (ADR-0087 condition 3): the candidate
        (`next_item`), its real cost (`needed_px`), the room (`free_px`), the ordering
        consequence (`own_last_px`, `own_last_block`, `own_last_whole_px`, `own_last_basis`),
        the decision (`why`) and the page as drawn (`drawn_px`, `drawn_share`) — so a reader
        never joins it to the page row to see what the page became. **The metric is advisory**:
        it reports what a page considered and what it became, and never becomes a gate, because
        a page may rightly stay short.
        """
        here = furniture.capacity_for(box, receiving.role, receiving.number)
        drawn = float(receiving.used_px or 0.0)
        pages[-1] = replace(
            receiving,
            opening_refused=Reason(
                "page",
                "page.opening-declined",
                {
                    "page": receiving.number,
                    "next_item": giving.item,
                    "why": why,
                    "drawn_px": round(drawn, 1),
                    "drawn_share": round(drawn / here, 3) if here > 0 else None,
                    **params,
                },
            ),
        )
        return None

    if giving.item in pinned:
        # The owner's pin decided which sheet introduces this story. A producer does not move that
        # decision to the previous sheet to fill a foot (TASK-DK0326, TASK-DK0341).
        return decline("the owner pinned this story's place, so its head stays on its own page")
    capacity = furniture.capacity_for(box, receiving.role, receiving.number)
    room = capacity - receiving.used_px
    needed = opening_price(box)
    own_last_block = receiving.blocks[-1] if receiving.blocks else None
    own_last, own_basis = part_px(
        previous,
        own_last_block,
        previous.pages[-1].number if previous.pages else None,
        receiving.picture_boxes,
    )
    # The opening is a prefix of the story's first run, priced by what a head and four lines cost:
    # taking the whole run would empty a page whose first run is the page (TASK-DK0341).
    moved: list[int] = []
    for block in giving.blocks:
        if not span.start <= block < span.end:
            continue
        if len(moved) >= len(giving.blocks) - 1:
            break
        if moved and head_px(box) + sum(block_px(taken, one) for one in moved) >= needed:
            break
        moved.append(block)
    if not moved:
        return decline("its own first run is the whole page: taking it would leave no page")
    if any(item.kind == "image" for item in taken.printable if item.block in moved):
        # A picture has a declared box and a floor, and a page that took it would own its height.
        # The opening is text: the head and the words, never the art (TASK-DK0339).
        return decline("the story opens on a picture, and a picture takes its own room")
    if room - needed < own_last:
        return decline(
            "the room would not pay the opening and this page's own last part",
            free_px=round(room, 1),
            needed_px=round(needed, 1),
            own_last_px=round(own_last, 1),
            own_last_block=own_last_block,
            own_last_whole_px=round(block_px(previous, own_last_block), 1),
            own_last_basis=own_basis,
        )
    moved = tuple(moved)
    moved_px = head_px(box) + sum(block_px(taken, block) for block in moved)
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
                ranges=(BlockRange(span.start, moved[-1] + 1),),
                passages=tuple(row for row in giving.passages if row.range.start == span.start),
                segment=giving.segment,
                opens=giving.opens,
                head=(giving.opens, giving.head),
            ),
        ),
    )
    rows[0] = replace(
        giving,
        opening_handed=Reason(
            "page",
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
        used_px=max(0.0, giving.used_px - moved_px),
        blocks=tuple(block for block in giving.blocks if block not in moved),
        ranges=tuple(
            replace(span_, start=moved[-1] + 1) if span_.start == span.start else span_
            for span_ in giving.ranges
            if span_.end > moved[-1] + 1
        ),
        passages=tuple(
            row
            for row in giving.passages
            if row.range.start != span.start or row.range.end > moved[-1] + 1
        ),
        opens=False,
        head=("", "", ""),
    )
    pages[-1] = replace(
        pages[-1],
        opening_shared=Reason(
            "page",
            "page.opening-shared",
            {
                "page": receiving.number,
                "next_item": giving.item,
                "blocks": list(moved),
                "used_px": round(moved_px, 1),
                "free_px": round(room, 1),
                "free_after_px": round(room - moved_px, 1),
            },
        ),
    )
