"""What a page states, and what it costs: the records a rebuilt page keeps.

Two places rebuild a page from the material it will hold — a boundary cut
(`pagination.split_at_boundaries`) and the balance move at the end of `pagination.paginate`). Both
have to answer one question: **which rows belong to this page?** A picture row follows its block, a
repeat follows the block it repeats, and a reduction follows its block, so a page never states a
picture it moved away and never keeps a repeat whose material it no longer holds.

The answer lives here, once, because a second copy of it is how a page came to keep a picture's
charge and lose the picture (TASK-DK0280): the balance move rebuilt `blocks`, `used_px`, `reason`
and `shrunk` and forgot the rest. The charge is the same question asked on the other side — a page
spends what its rows cost: a block at the box its picture row declares, a repeat at the height it
carries.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from app.composition.intent.pagination import Fitted

__all__ = ["Heighted", "charge", "merged_repeats_from", "records_for", "repeats_for"]


class Heighted(Protocol):
    """The one field the charge needs from a block: what it costs its page when no row says.

    A read-only property, because the record it reads is frozen: a protocol that asked for a
    settable attribute would refuse the paginator's own `Item`.
    """

    @property
    def height(self) -> float: ...


def merged_repeats_from(previous: Fitted, page: Fitted) -> tuple[int, ...]:
    """The source block of every repeat, for two pages a fold or a move prints as one.

    One entry per repeat in each page, in the order the repeats are listed, so a merged page's
    `repeats_from` stays the same length as its `repeats`. A page that does not state its sources
    makes the merged page unable to state them: the result is empty rather than a tuple that
    pairs a name with the wrong block.
    """
    both = (previous, page)
    if any(len(p.repeats_from) != len(p.repeats) for p in both):
        return ()
    return tuple(source for p in both for source in p.repeats_from)


def repeats_for(
    page: Fitted, kept: set[int], *, first: bool
) -> tuple[tuple[tuple[str, float], ...], tuple[int, ...]]:
    """The repeats a page prints when it holds `kept`, and the source block of each.

    A repeat prints with the material it repeats: a page holding `page.repeats_from[i]` keeps that
    row and a page holding none prints none. A source the page does not state cannot be read as
    "every page holds it" — that is how one pull quote printed on two sheets — so an unstated
    repeat stays on the page `first` names the beginning of, and the caller records it.
    """
    if len(page.repeats_from) != len(page.repeats):
        return (page.repeats, ()) if first else ((), ())
    kept_rows = [
        (name, height, source)
        for (name, height), source in zip(page.repeats, page.repeats_from, strict=True)
        if source in kept
    ]
    return (
        tuple((name, height) for name, height, _source in kept_rows),
        tuple(source for _name, _height, source in kept_rows),
    )


def records_for(
    page: Fitted, blocks: Sequence[int], *, first: bool
) -> tuple[
    tuple[tuple[int, float, float], ...],
    tuple[tuple[int, float, float], ...],
    tuple[tuple[str, float], ...],
    tuple[int, ...],
]:
    """The records a page keeps when it holds only `blocks`: reductions, pictures, repeats, sources.

    A row follows the block it names. `first` is passed on to `repeats_for`: it names the page a
    repeat with an unstated source stays on.
    """
    kept = set(blocks)
    repeats, sources = repeats_for(page, kept, first=first)
    return (
        tuple(row for row in page.shrunk if row[0] in kept),
        tuple(row for row in page.pictures if row[0] in kept),
        repeats,
        sources,
    )


def charge(
    blocks: Sequence[int],
    pictures: Sequence[tuple[int, float, float]],
    repeats: Sequence[tuple[str, float]],
    by_block: Mapping[int, Heighted],
) -> float:
    """What a page spends: its blocks, a picture at the box it was given, plus its repeats.

    A picture is charged the box the placement loop declared for it (`pictures`), not the estimate
    its row arrived with: the loop charges the declared box, so a page rebuilt from its records must
    ask the same number or its charge and its records disagree by the difference.
    """
    boxes = {block: height for block, height, _width in pictures}
    return sum(boxes.get(block, by_block[block].height) for block in blocks) + sum(
        px for _name, px in repeats
    )
