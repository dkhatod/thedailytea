"""A page and the material on it: the two dataclasses the whole slice reads.

Split out of `contract.py` when the producer landed (TASK-DK0341): a page may now hold a second
placement — the next story's opening — so `Page` and `Placement` are the page's own model rather
than the contract's, and `contract.py` imports them like every other reader does. The move states
no new fact: one-placement plans are byte-identical, which is the property the six digests pin.

`Page` states a page's **first** placement in its own fields, because that is what every consumer
already read; `extra` carries the further placements, and a page's totals are the sum. A page with
no `extra` derives exactly what it derived before the split.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.composition.intent.devices import BlockRange
from app.composition.intent.segments import Segment
from app.composition.intent.terms import Reason

__all__ = ["OwnerKey", "OwnerRow", "Page", "Passage", "Placement", "owner_rows"]

#: Which story a block belongs to, for page breaking: `(story key, kind, title)`.
type OwnerRow = tuple[str, str, str | None]
#: One block, in one item. A block index is meaningful only inside its own body, so the key carries
#: the item: two items each with a block 3 are two blocks, and a map keyed by the index alone wrote
#: one entry and read the other's (TASK-DK0341).
type OwnerKey = tuple[str, int]


def owner_rows(owner: Mapping[OwnerKey, OwnerRow], item: str) -> dict[int, OwnerRow]:
    """One item's rows of the owner map, keyed by block: the only key a page of one item needs.

    The one place a block index alone is the right key, and it says whose blocks they are. A
    reader of one item's pages — the paginator, the boundary split, the fold — is handed this, so
    no reader ever holds a map two items could collide in, and the map itself cannot (TASK-DK0341).
    """
    return {block: row for (owner_item, block), row in owner.items() if owner_item == item}


@dataclass(frozen=True)
class Passage:
    """A run of paragraph blocks shown on one page, with the text it shows."""

    range: BlockRange
    texts: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {"range": self.range.as_dict(), "texts": list(self.texts)}


@dataclass(frozen=True)
class Placement:
    """One piece of material on a page: the words, their ranges, and how they got there.

    A page may carry **more than one** (TASK-DK0341): after a story ends its sheet may take the
    next story's head and opening lines, and the next story still prints whole — a page never
    carries a teaser. A page with one placement derives it from the page's own fields, so the plan
    is byte-identical and every consumer keeps reading `Page` while the model gains the room for
    the second.

    One placement is the unit a reader resolves: `item` is the body its `ranges` index, `role` is
    the job this material does on this page (a page's own role is its first placement's), and
    `used_px` is what it spends. `Page.used_px` is the sum.
    """

    item: str
    role: str
    used_px: float
    blocks: tuple[int, ...] = ()
    ranges: tuple[BlockRange, ...] = ()
    passages: tuple[Passage, ...] = ()
    pictures: tuple[str, ...] = ()
    picture_boxes: tuple[tuple[int, float, float], ...] = ()
    deferred_blocks: tuple[int, ...] = ()
    repeats: tuple[tuple[str, float], ...] = ()
    shrunk: tuple[tuple[int, float, float], ...] = ()
    segment: Segment | None = None
    opens: bool = False
    #: The three lines this placement prints above its **own** body. `opens` says which of them
    #: print, exactly as it does on the page (`heads.head_words` is the one rule): the words, never
    #: the verdict. Two shapes for one field let a reader of the plan see a title where the drawing
    #: printed none.
    head: tuple[str, str, str] = ("", "", "")
    refused: Reason | None = None
    proposed: str | None = None
    earned: Reason | None = None

    def as_dict(self) -> dict[str, Any]:
        """The placement as data. Key names are the page's, so a reader of one reads both."""
        return {
            "item": self.item,
            "role": self.role,
            "used_px": round(self.used_px, 1),
            "blocks": list(self.blocks),
            "ranges": [span.as_dict() for span in self.ranges],
            "passages": [row.as_dict() for row in self.passages],
            "pictures": list(self.pictures),
            "picture_boxes": [list(row) for row in self.picture_boxes],
            "deferred_blocks": list(self.deferred_blocks),
            "repeats": [[name, round(height, 1)] for name, height in self.repeats],
            "shrunk": [list(row) for row in self.shrunk],
            "segment": None if self.segment is None else self.segment.as_dict(),
            "opens": self.opens,
            "head": list(self.head),
            "refused": None if self.refused is None else self.refused.as_dict(),
            "proposed": self.proposed,
            "earned": None if self.earned is None else self.earned.as_dict(),
        }


@dataclass(frozen=True)
class Page:
    """One page of the slice: what it prints, and why it prints that."""

    number: int
    role: str
    reason: Reason
    # The item whose body `blocks` and `ranges` index. An edition prints several items, and a block
    # index is only meaningful inside one body: a reader that resolves it against the lead's body
    # draws another item's text under this page's head (TASK-DK0291).
    item: str = ""
    # The blocks the page prints, in the order the paginator put them down. Not derivable from
    # `ranges`: a deferred picture can print behind the tail of a continued paragraph, and a set
    # of runs cannot say which of the two comes first. One author for the order — the paginator —
    # and the plan draws it.
    blocks: tuple[int, ...] = ()
    ranges: tuple[BlockRange, ...] = ()
    passages: tuple[Passage, ...] = ()
    pictures: tuple[str, ...] = ()
    # The declared box of every picture on the page: (block, height_px, width_px). One number
    # for the plan, the renderer and the gate, so the drawn box can be compared with it.
    picture_boxes: tuple[tuple[int, float, float], ...] = ()
    # Pictures that did not fit at or above their floor where they arrived, and print here.
    deferred_blocks: tuple[int, ...] = ()
    # The display repeats this page carries ("pull_quote", "figure"), with what each costs it.
    # A repeat costs the page its height, so the page that prints it is the page that made
    # room for it. Not `devices`: the plan's `devices` is the verdict for every device, used
    # or withheld, and one name for two facts is how a claim starts disagreeing with itself.
    repeats: tuple[tuple[str, float], ...] = ()
    jump_head: str | None = None
    #: Removed with the cap-and-tail rule (TASK-DK0300): a story prints whole, so no page continues
    #: past another story. Kept as `None` on the plan for one revision; nothing sets it.
    continues_from: int | None = None
    continues_on: int | None = None
    note: str | None = None
    #: The role this page was planned to have and could not keep, with what it wanted and what the
    #: page's own material had. `role` above is then the fallback (`reading`), and this is why —
    #: a downgrade a reader can audit, never a silent one (ADR-0071 §7, Q88 §1.3).
    refused: Reason | None = None
    #: The role the sequence proposed for the material this page opens, and `None` on a page that
    #: opens nothing new (a continuation). Beside `role`, so a reader can compare what was proposed
    #: with what the page carries without re-planning the sequence (Q98 §2).
    proposed: str | None = None
    #: The proposal this page's own material carried, with the facts that carried it. `refused` is
    #: its mirror: a page records one or the other, or neither when there was no proposal.
    earned: Reason | None = None
    #: Does this page **begin** the piece it prints? One author for the question: the contract asks
    #: it of the pages it has already built (`cues.prints_piece`), and the head the page prints, the
    #: section opener and the incoming cue all read this answer instead of asking again.
    opens: bool = False
    #: The three lines this page prints above its body — its own piece's title where it begins one,
    #: and the deck and byline only on the page that introduces the story (`heads.head_words`).
    #: Stated on the page because it is a fact about the page: the fold states it in the key a
    #: measured height is filed under, and a plan that re-derived it would be a second author.
    head: tuple[str, str, str] = ("", "", "")
    used_px: float = 0.0
    overflow_px: float = 0.0
    shrunk: tuple[tuple[int, float, float], ...] = ()
    # Which piece of material the page prints: its own title, or the label of a kind.
    segment: Segment | None = None
    # The block the page is named for: its first substantive one, in the contract's own words.
    # One author for the fact, because the ledger compares the running title with it and the
    # reader reads the title. `None` on a page that prints no body block (the back page).
    identity_block: int | None = None
    # Every piece of material the page prints, in reading order. One page can carry the tail
    # of one story and the start of the next; the reader is told where the second begins
    # instead of being handed it under the first story's name.
    identity: tuple[Segment, ...] = ()
    #: The owner's pins this page honours, on the page that prints the story they decided prints:
    #: `pinned-by-owner {what, value, at}`. Bound to the field it decided — this page carries this
    #: story — rather than asserted beside it. Absent from `as_dict` when empty, so an edition with
    #: no pin is byte-identical to the one this engine printed before (TASK-DK0326).
    pins: tuple[Reason, ...] = ()
    #: The placements past the first: the next story's opening, when this page's foot had the room
    #: the share rule asks for (`placement.opening_join`). Empty on every page that carries one
    #: piece, which is every page of a one-item edition — the six digests are unchanged.
    extra: tuple[Placement, ...] = ()
    #: Why this page carries no opening, when the producer looked and passed: `page.opening-
    #: declined` with the numbers. Not a defect — a deep page is not a hole — and not a silence,
    #: because a showcase page with nothing to carry must say what the day had instead.
    opening_refused: Reason | None = None
    #: The page that gave up its opening to the page before it: `page.opening-handed`, with the
    #: rows and what they cost. Its own record, because a page that hands air to a neighbour is
    #: not a page whose neighbour's record explains it (TASK-DK0341 falsifier 2).
    opening_handed: Reason | None = None
    #: The page that took the next story's opening: `page.opening-shared`, with the room it had
    #: and the room it kept. The second placement states what prints; this states the decision.
    opening_shared: Reason | None = None

    @property
    def fits(self) -> bool:
        return self.overflow_px <= 0.5

    @property
    def placements(self) -> tuple[Placement, ...]:
        """The material on this page, in reading order: its own fields, then what it was handed."""
        return (self.first_placement, *self.extra)

    @property
    def first_placement(self) -> Placement:
        """The page's own material, derived from the fields that have always stated it."""
        return Placement(
            item=self.item,
            role=self.role,
            used_px=self.used_px - sum(more.used_px for more in self.extra),
            blocks=self.blocks,
            ranges=self.ranges,
            passages=self.passages,
            pictures=self.pictures,
            picture_boxes=self.picture_boxes,
            deferred_blocks=self.deferred_blocks,
            repeats=self.repeats,
            shrunk=self.shrunk,
            segment=self.segment,
            opens=self.opens,
            head=self.head,
            refused=self.refused,
            proposed=self.proposed,
            earned=self.earned,
        )

    def as_dict(self) -> dict[str, Any]:
        row: dict[str, Any] = {
            "number": self.number,
            "role": self.role,
            "reason": self.reason.as_dict(),
            "blocks": list(self.blocks),
            "ranges": [r.as_dict() for r in self.ranges],
            "passages": [p.as_dict() for p in self.passages],
            "pictures": list(self.pictures),
            "picture_boxes": [list(row) for row in self.picture_boxes],
            "deferred_blocks": list(self.deferred_blocks),
            "repeats": [[name, round(height, 1)] for name, height in self.repeats],
            "jump_head": self.jump_head,
            "note": self.note,
            "refused": None if self.refused is None else self.refused.as_dict(),
            "proposed": self.proposed,
            "earned": None if self.earned is None else self.earned.as_dict(),
            "opens": self.opens,
            "head": list(self.head),
            "used_px": round(self.used_px, 1),
            "overflow_px": round(self.overflow_px, 1),
            "fits": self.fits,
            "shrunk": [list(row) for row in self.shrunk],
            "segment": None if self.segment is None else self.segment.as_dict(),
            "identity_block": self.identity_block,
            "identity": [piece.as_dict() for piece in self.identity],
        }
        if self.pins:
            row["pins"] = [reason.as_dict() for reason in self.pins]
        if self.opening_refused:
            row["opening_refused"] = self.opening_refused.as_dict()
        if self.opening_handed:
            row["opening_handed"] = self.opening_handed.as_dict()
        if self.opening_shared:
            row["opening_shared"] = self.opening_shared.as_dict()
        if self.extra:
            # Absent when a page carries one piece, so a one-item plan keeps its bytes (the six
            # digests). Present when it carries more, because a page drawn and unaccounted is the
            # class this codebase removes (TASK-DK0341).
            row["placements"] = [placed.as_dict() for placed in self.placements]
        return row
