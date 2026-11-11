"""Where a page's material continues: the rule behind the plan's two cue fields (Q19, Q61).

The plan states, per page, whether the piece it opens with began on an earlier page and which
block of material on it continues on the next one; `report.py`'s `cue_findings` reads those
fields back against the drawn page. One author for the rule, and it is this module: the words the
surface prints are the plan's (`_page_label`), the facts are read from the contract's own ranges
and identities, and nothing here draws.

**Why it is its own module.** It was three private functions in `plan.py` until the role record
(the sequence's proposal, the role a page carries, the reserve it was charged) pushed that file
past its budget. The cue is a decision about *continuation*, not about what a page's rows look
like, so the extraction splits on a real seam rather than a line count. The tests that pin the
jump fields (`test_composition_s1d.py`) were not touched by the move, which is the proof it is
one.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.composition.intent.contract import Contract, Page
from app.composition.intent.segments import Segment, is_substantive

__all__ = ["continues_on_next", "piece_around", "prints_piece"]


def prints_piece(page: Page, piece: Segment | None, body: Sequence[Mapping[str, Any]]) -> bool:
    """Does this page print the piece's own words?

    A divider, a rule or the plate that closes a story is not the story: a page that printed
    nothing of a piece but its closing divider has finished it, and a cue from that page would
    promise a continuation the reader will not find.
    """
    if piece is None:
        return False
    return any(
        is_substantive(body[index])
        for span in page.ranges
        for index in range(max(span.start, piece.start), min(span.end, piece.end))
    )


def piece_around(
    contract: Contract, page: Page, body: Sequence[Mapping[str, Any]]
) -> tuple[bool, bool]:
    """(an earlier page printed the piece its head names, a later page prints it).

    One fact, two users. The display head prints only where the piece begins - no earlier page
    printed any of it - and the incoming cue says where that piece came from. Asking "does the
    previous page's *head* name this piece" instead was false for a piece that opened at the foot
    of a page whose head named the story before it: `long-read` A4 printed "The OpenAI Saudi spy
    caper" as a display head under a running head that already said it, and then dropped the
    reader into its middle with no "continued from".

    The *outgoing* cue is no longer this function's business: an out-cue belongs to any material
    on the page that continues on the next one, not to the page's own piece
    (`continues_on_next`).
    """
    before = any(
        prints_piece(row, page.segment, body) for row in contract.pages if row.number < page.number
    )
    after = any(
        prints_piece(row, page.segment, body) for row in contract.pages if row.number > page.number
    )
    return before, after


def continues_on_next(
    page: Page, following: Page | None, body: Sequence[Mapping[str, Any]]
) -> int | None:
    """The block on the next page that continues material this page prints, or None.

    Owner's Q19: a page prints an out-cue **when any material on it continues on the next page**,
    naming that material's page. The old rule asked whether the page's *own* piece went on, so
    `long-read` A4 page 6 — which ends story A and starts story B, continuing on page 7 — printed
    only "continued from A5", and the reader had nothing telling them B went on. Two shapes
    count, and both are read from blocks rather than from the page's name: a block printed on
    both pages (a continued paragraph), or a substantive block of a piece this page also prints.
    A divider or a plate is not the story (`prints_piece`), so it never promises a page.
    """
    if following is None:
        return None
    pieces = {(piece.start, piece.end) for piece in page.identity}
    shared = [piece for piece in following.identity if (piece.start, piece.end) in pieces]
    if not shared:
        return None
    printed_twice = set(page.blocks) & set(following.blocks)
    for block in following.blocks:
        if block in printed_twice and is_substantive(body[block]):
            return block
    for block in following.blocks:
        if is_substantive(body[block]) and any(
            piece.start <= block < piece.end for piece in shared
        ):
            return block
    return None
