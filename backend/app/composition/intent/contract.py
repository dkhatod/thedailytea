"""Build the intent contract, and check that it still describes the source.

The contract answers five questions about one edition of material, and refuses to
answer them by guessing:

* which item leads, and why that one (provenance, not taste);
* which sentences may be pulled out verbatim, and where each came from;
* which numbers the item states, with the clause that states them;
* for each device, whether it is used or withheld, as `{kind, code, params}`;
* which constraints hold the page to the source.

A range is a half-open span of block indices into the item's `body`, exactly as the
frozen material stores it (`harness-local/freeze/*/material.json`). A range that is
shown is either drawn as body text or drawn as the device that claimed it: a block
is printed once, never twice.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Final, cast

from app.composition.intent import furniture
from app.composition.intent.devices import (
    BlockRange,
    Device,
)
from app.composition.intent.devices import (
    Figure as Figure,
)
from app.composition.intent.devices import (
    Sentence as Sentence,
)
from app.composition.intent.furniture import role_for
from app.composition.intent.geometry import PageBox
from app.composition.intent.holds import Held, closes, held_blocks_of, held_needs_block, settled
from app.composition.intent.lead import Lead
from app.composition.intent.material_digest import material_sha256
from app.composition.intent.media_art import MEDIA_KINDS, with_media_art
from app.composition.intent.pagination import Item, drawn_chars, estimate_height
from app.composition.intent.pin import (
    Pin,
    PinRefused,
    enforce,
    order,
    page_pins,
    pinned_lead,
    resolve,
    stories_of,
)
from app.composition.intent.segments import (
    Exclusion,
    Gap,
    Segment,
    Segmentation,
    ShortBlock,
    is_substantive,
    short_blocks,
)
from app.composition.intent.terms import Finding, Reason

if TYPE_CHECKING:  # pragma: no cover - typing only
    pass

# A page needs enough text to hold a measure. Below this, the honest outcome is one
# page and a stated refusal; two thin pages are a layout with a hole in it.
MIN_PAGE_BLOCKS: Final[int] = 8


class ContractError(ValueError):
    """The material cannot be composed into this contract, and saying so is better."""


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
    carries a teaser. Today every page carries exactly one, derived by `Page.placements` from the
    page's own fields, so the plan is byte-identical and every consumer keeps reading `Page` while
    the model gains the room for the second.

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
    head: tuple[bool, tuple[str, str, str]] = (False, ("", "", ""))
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

    @property
    def fits(self) -> bool:
        return self.overflow_px <= 0.5

    @property
    def placements(self) -> tuple[Placement, ...]:
        """The material on this page, in reading order. One, until the second placement lands.

        Derived from the page's own fields today, which is what makes the refactor a move: a
        caller that reads placements now reads the same numbers `Page` states, and when a page
        carries an opening the tuple grows and the page's totals become the sum (TASK-DK0341).
        """
        return (
            Placement(
                item=self.item,
                role=self.role,
                used_px=self.used_px,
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
            ),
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
        return row


@dataclass(frozen=True)
class Constraint:
    """A rule the plan must obey; a rendered page that breaks it is not accepted."""

    code: str
    text: str

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "text": self.text}


@dataclass(frozen=True)
class Contract:
    lead: Lead
    pages: tuple[Page, ...]
    #: Every item's devices, by item id: a pull quote and a figure are chosen from **one** item's
    #: body, so a page reads its own item's (TASK-DK0291). `devices` below is the lead's view.
    item_devices: Mapping[str, Mapping[str, Device]]
    structure: Mapping[str, Device]
    held: tuple[Held, ...]
    constraints: tuple[Constraint, ...]
    source: Mapping[str, Any]
    box: Any = None
    #: The digest of the material this contract was built from (`intent.material_digest`). The plan
    #: copies it, so a page height is filed only under the material the browser's page was cut
    #: from: an edited block keeps its index, and its height is not this one's.
    material_sha256: str = ""
    heights: Mapping[int, float] = field(default_factory=dict)
    findings: tuple[Finding, ...] = ()
    segmentation: Segmentation = field(default_factory=lambda: Segmentation(()))
    #: Every printed item's own segmentation, keyed by item (TASK-DK0300). A block index is only
    #: meaningful inside one body, and an edition prints several: `segmentation` is the item the
    #: paper opens on, and a reader that resolves any page's blocks against it draws story A's
    #: piece under story B's row — or throws, when B's body is shorter than A's.
    segmentations: Mapping[str, Segmentation] = field(default_factory=dict)

    def segments_of(self, item: str) -> Segmentation:
        """One item's pieces. A block index is meaningful only inside its own body.

        `segmentation` is the item the paper opens on; an edition of several stories asks this
        instead, or a reader draws story B's row under story A's title (TASK-DK0300).
        """
        return self.segmentations.get(item, self.segmentation)

    exclusions: tuple[Exclusion, ...] = ()
    #: The seams that still stand, after a hold has taken its blocks out of the paper: one block,
    #: one disposition. Every reader of the unresolved seams asks this, not `segmentation.gaps`.
    unresolved: tuple[Gap, ...] = ()
    accounting: Mapping[str, Mapping[str, int]] = field(default_factory=dict)
    #: Short blocks and what the classifier made of them (`segments.short_block_kind`). An
    #: observation: nothing refuses on it and nothing changes on the page.
    short_blocks: tuple[ShortBlock, ...] = ()
    #: Repeats that printed because identity could not prove sameness (Q34): the opposite
    #: observation to `exclusions`, since the reader gets this picture.
    identity_uncertain: tuple[Reason, ...] = ()
    #: The sequence this edition was composed under, when one was given: what each page is for,
    #: what was refused and what was left unplaced. Frozen with the contract, because a page's
    #: role is part of what it prints and an archived edition keeps the roles it was printed with.
    sequence: Any = None
    #: The roles the pages were **cut against**, in page order: the sequence's schedule, which is
    #: shorter than the pages when later ones are continuations. It is the reserve every page paid
    #: and the key a measured height is filed under (`folding.stated_pages`), so a reader of the
    #: plan needs it stated rather than re-derived — `plan["schedule"]` copies it.
    schedule: tuple[str, ...] = ()

    @property
    def devices(self) -> Mapping[str, Device]:
        """The **lead's** devices: the edition view a one-item paper has always read."""
        return self.item_devices.get(self.lead.item, {})

    def devices_of(self, item: str) -> Mapping[str, Device]:
        """One item's devices, keyed by name: the page that prints it reads these."""
        return self.item_devices.get(item, {})

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": 1,
            "lead": self.lead.as_dict(),
            "pages": [page.as_dict() for page in self.pages],
            "devices": {name: device.as_dict() for name, device in self.devices.items()},
            "structure": {name: device.as_dict() for name, device in self.structure.items()},
            "held": [row.as_dict() for row in self.held],
            "short_blocks": [row.as_dict() for row in self.short_blocks],
            "identity_uncertain": [row.as_dict() for row in self.identity_uncertain],
            "constraints": [rule.as_dict() for rule in self.constraints],
            "segments": self.segmentation.as_dict(),
            "exclusions": [row.as_dict() for row in self.exclusions],
            "accounting": {kind: dict(row) for kind, row in self.accounting.items()},
            "source": {
                "name": self.source.get("name"),
                "items": [i["id"] for i in self.source["items"]],
            },
            "sequence": None if self.sequence is None else self.sequence.as_dict(),
            "schedule": list(self.schedule),
            "material_sha256": self.material_sha256,
            "geometry": self.box.as_dict() if self.box is not None else None,
            "findings": [finding.as_dict() for finding in self.findings],
        }


#: The owner's page budget for one edition: 4 to 16 pages by material (TASK-DK0291).
MIN_EDITION_PAGES: Final[int] = 4
MAX_EDITION_PAGES: Final[int] = 16

CONSTRAINTS: Final[tuple[Constraint, ...]] = (
    Constraint("text.verbatim", "Every printed sentence is a sentence the source states."),
    Constraint(
        "body.once", "A block is printed once: a device claims its block or body text shows it."
    ),
    Constraint("range.kept", "Every printed block maps to a range in the frozen input."),
    Constraint("context.preserved", "A device prints its clause, not a number alone."),
)


def _body(envelope: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    return list(envelope.get("body") or ())


def _paragraphs(body: Sequence[Mapping[str, Any]]) -> list[int]:
    return [
        index
        for index, block in enumerate(body)
        if block.get("kind") == "paragraph" and block.get("text")
    ]


def continued_blocks(contract: Contract) -> frozenset[int]:
    """Blocks the paginator continued across a page break, with a record naming both pages.

    A paragraph may print on two pages **only** when a `paragraph.continued` record names both:
    the exemption is the record, not a tolerance. Every other second appearance stays
    `body.duplicated`, which is what makes "a paragraph is one block" an assertion and not a
    coincidence. The same rule is what the ledger applies to the drawn page.
    """
    return frozenset(
        int(row.params["block"])
        for row in contract.findings
        if row.code == "paragraph.continued" and "block" in row.params
    )


def _pictures(body: Sequence[Mapping[str, Any]]) -> list[str]:
    return [
        str(block["url"]) for block in body if block.get("kind") == "image" and block.get("url")
    ]


def _choose_lead(items: Sequence[Mapping[str, Any]]) -> int:
    """The most substance wins, ties go to edition order. No model, no taste."""
    best, best_score = 0, -1.0
    for index, envelope in enumerate(items):
        score = float(len(_paragraphs(_body(envelope))))
        if score > best_score:
            best, best_score = index, score
    return best


def _story_key(row: Segment, *, lead_title: str) -> tuple[str, str, str | None]:
    """Which story a block belongs to, for page breaking.

    A section belongs to the story it sits in: a section mark gives a page its own title,
    but it does not make the material a different story, so the text keeps flowing. A
    second item and closing matter do: they get a page of their own, under their own name.
    """
    if row.kind in ("lede", "section"):
        return (f"lead:{lead_title}", row.kind, row.title)
    return (f"{row.kind}:{row.start}", row.kind, row.title)


def _runs(blocks: Sequence[int]) -> tuple[BlockRange, ...]:
    """The contiguous runs a page holds. An excluded block between them is not a range."""
    if not blocks:
        return ()
    runs: list[BlockRange] = []
    start = previous = blocks[0]
    for block in blocks[1:]:
        if block != previous + 1:
            runs.append(BlockRange(start, previous + 1))
            start = block
        previous = block
    runs.append(BlockRange(start, previous + 1))
    return tuple(runs)


def _pictures_in(body: Sequence[Mapping[str, Any]], span: BlockRange) -> tuple[str, ...]:
    return tuple(
        str(block["url"])
        for block in body[span.start : span.end]
        if block.get("kind") == "image" and block.get("url")
    )


def _paragraph_ranges(body: Sequence[Mapping[str, Any]], span: BlockRange) -> tuple[Passage, ...]:
    """Contiguous paragraph runs inside `span`, with their verbatim text."""
    runs: list[Passage] = []
    start: int | None = None
    texts: list[str] = []

    def close(end: int) -> None:
        nonlocal start, texts
        if start is not None:
            runs.append(Passage(BlockRange(start, end), tuple(texts)))
        start, texts = None, []

    for index in range(span.start, span.end):
        block = body[index]
        if block.get("kind") == "paragraph" and block.get("text"):
            if start is None:
                start = index
            texts.append(str(block["text"]))
        else:
            close(index)
    close(span.end)
    return tuple(runs)


def _with_height(
    device: Device, name: str, box: PageBox, measured: Mapping[str, float] | None
) -> Device:
    """Give a repeat the height it costs, from the render when a render has been seen."""
    if not device.used or device.payload is None:
        return device
    chars = len(str(getattr(device.payload, "text", "") or ""))
    height = (measured or {}).get(name)
    return replace(
        device,
        height_px=float(height) if height is not None else box.display_px(name, chars),
    )


def _as_placed(device: Device, placed: frozenset[str], name: str) -> Device:
    """A repeat that no page made room for did not print: its verdict says so.

    The paginator records where each repeat landed (`Fitted.repeats`), so "does it print" has
    one answer. A device left `used` while the plan draws nothing is how the ledger came to
    report a repeat the reader never saw.
    """
    if not device.used or name in placed:
        return device
    return replace(
        device,
        used=False,
        reason=Reason(
            "device",
            "device.withheld-for-space",
            {
                "device": name,
                "block": device.payload.range.start if device.payload else None,
                "height_px": round(device.height_px, 1),
            },
        ),
    )


def _with_devices(items: Sequence[Item], devices: Mapping[str, Device]) -> list[Item]:
    """The reading flow with each repeat placed immediately after the block it repeats."""
    by_block = {
        device.payload.range.start: name
        for name, device in devices.items()
        if device.used and device.payload is not None
    }
    stream: list[Item] = []
    for item in items:
        stream.append(item)
        name = by_block.get(item.block)
        if name is not None:
            device = devices[name]
            stream.append(Item(item.block, "device", device.height_px, device=name))
    return stream


def page_items(
    body: Sequence[Mapping[str, Any]],
    box: PageBox,
    heights: Mapping[int, float] | None,
    image_shapes: Mapping[int, tuple[int, int]] | None = None,
) -> list[Item]:
    """One paginator item per source block: measured height when available, else estimated.

    A picture's height is not a measurement from the last render. It is the height the
    picture takes at the full column width with its aspect preserved (`content_w * h / w`),
    from the browser's measurement of the asset. That number is stable across passes, so
    placing a picture does not depend on how tall the previous pass drew it.
    """
    measured, column = heights or {}, drawn_chars(box)
    shapes = image_shapes or {}
    items: list[Item] = []
    for index, block in enumerate(body):
        kind = str(block.get("kind") or "")
        rows = len(block.get("items") or ()) if kind == "list" else 0
        text = str(block.get("text") or "")
        if kind == "list" and not text:
            # A list's words are its items, not a count of them (TASK-DK0338): three items of
            # 221, 248 and 366 characters are eighteen lines on a 390px page.
            text = " ".join(str(row) for row in block.get("items") or ())
        # A measured height is what the block costs the page: its box and the margins that
        # separate it from its neighbours, which the probe reads from the style sheet. The
        # estimate adds `para_gap` for the same reason. Both are what the page spends, so the
        # paginator compares like with like.
        height = float(measured.get(index, estimate_height(kind, text, box, rows=rows)))
        picture_px = None
        aspect = None
        shape = shapes.get(index)
        if kind == "image" and shape and shape[0] > 0 and shape[1] > 0:
            aspect = shape[0] / shape[1]
            picture_px = box.content_w / aspect
            height = picture_px
        items.append(
            Item(
                block=index,
                kind=kind,
                height=height,
                # A wrap of the block's own text at the column the page draws, never a height
                # divided into rows: 655 characters is 16 lines at 42 a column, 9 at 73, and a
                # stored height cannot say which page it was drawn on (TASK-DK0321).
                lines=0 if kind == "image" else max(1, math.ceil(len(text) / column)),
                measured=index in measured,
                rows=rows,
                text=text or None,
                picture_px=picture_px,
                aspect=aspect,
            )
        )
    return items


def _identity_block(
    found: Segmentation, blocks: Sequence[int], body: Sequence[Mapping[str, Any]]
) -> int:
    """The block a page is named for: its first **substantive** one, and not a lead-in mark.

    A page can open with a divider, a rule, a plate or a credit. None of them is a story, and
    naming the page after one is how `long-read` A4 page 7 came to be called "The states come
    for OpenAI": its first block was the cube divider that ends that story. A one-block section
    mark that the next piece names at once ("Following") is not an identity either, for the
    same reason it prints no opener of its own (`redundant_opener`).
    """
    for block in blocks:
        if block >= len(body) or not is_substantive(body[block]):
            continue
        piece = found.owner(block)
        if collapses_into_next(found.segments, segment_index(found, piece)):
            continue
        return block
    return blocks[0]


def _page_segment(found: Segmentation, block: int) -> Segment:
    """The identity a page carries: the piece the block `_identity_block` named belongs to.

    The page head names the material the reader is already in, because that is what the page
    opens with; the material that starts later is named where it starts (`Page.identity`, and a
    section opener on the plan's row). Taking the newest segment that *starts* on the page did
    the opposite, and `long-read` A4 page 6 came out called "The OpenAI Saudi spy caper" while
    its first three body blocks were the previous story's tail.
    """
    return found.owner(block)


def _page_identity(found: Segmentation, blocks: Sequence[int]) -> tuple[Segment, ...]:
    """Every piece of material the page prints, in reading order, each once."""
    pieces: list[Segment] = []
    for block in blocks:
        owner = found.owner(block)
        if not pieces or pieces[-1].start != owner.start:
            pieces.append(owner)
    return tuple(pieces)


def collapses_into_next(pieces: Sequence[Segment], position: int) -> bool:
    """Is this piece a section mark, with another piece starting immediately after it?

    `long-read` prints a one-block section mark (block 34, "Following") and then the story
    title (block 35). Two openers stacked is the same defect as one sentence printed twice: an
    idea with two authors. The pair collapses into the later title, and the collapse is recorded
    (`opener.repeated`).
    """
    if position + 1 >= len(pieces):
        return False
    piece, following = pieces[position], pieces[position + 1]
    return piece.end - piece.start == 1 and following.start == piece.end


def redundant_opener(pieces: Sequence[Segment], position: int) -> bool:
    """Is this piece a lead-in the next piece names? Then it prints no opener of its own."""
    return collapses_into_next(pieces, position)


def segment_index(found: Segmentation, piece: Segment) -> int:
    """Where this piece sits in the whole material, not just on one page.

    Redundancy is a property of the source: a section mark at 34 and the story title at 35 are
    a pair whether or not a page break falls between them. Reading it off the page's own list
    made the pair depend on where the paginator cut, which is a second author for it.
    """
    return next(index for index, row in enumerate(found.segments) if row.start == piece.start)


def _keyed_heights(
    heights: Mapping[int, float] | Mapping[str, Mapping[int, float]] | None, lead: str
) -> Mapping[str, Mapping[int, float]] | None:
    """Measured heights, keyed by item. The one adapter: a flat map is the lead's.

    Every reader below takes the keyed form, so no caller of `build_intent` has to know which form
    it was handed and no layer has to ask twice (TASK-DK0299 step 1, a pure move).
    """
    if not heights:
        return None
    if isinstance(next(iter(heights)), str):
        return cast("Mapping[str, Mapping[int, float]]", heights)
    return {lead: cast("Mapping[int, float]", heights)}


def build_intent(
    material: Mapping[str, Any],
    *,
    shape: str = "a4",
    heights: Mapping[int, float] | Mapping[str, Mapping[int, float]] | None = None,
    image_shapes: Mapping[str, Mapping[int, tuple[int, int]]]
    | Mapping[int, tuple[int, int]]
    | None = None,
    device_heights: Mapping[str, float] | None = None,
    rendered_pages: Mapping[str, float] | None = None,
    sequence: Any = None,
    pin: Pin | None = None,
) -> Contract:
    """Read the frozen material, then paginate it by capacity for one page format.

    `heights` carries measured block heights (the probe's numbers), keyed by item and then by
    block: a block index is per item, so two items' block 2 are two numbers (TASK-DK0299). A flat
    map is one item's and is read as the lead's - the one-item case, adapted here once. Without it
    the paginator's estimate stands and the caller re-measures: measure → place → re-measure.
    `rendered_pages` is the whole-page re-measure, keyed by `folding.candidate_key`; the fold pass
    decides a merge on it, and this file only hands it on.

    `sequence` is the plan from `pages.plan_sequence` (pass 3): it says what each page is *for*,
    and every page is cut against the capacity its role leaves and takes that role for its
    position. Without it the paginator is the one this engine printed before roles existed — page
    one is the front and every page after it reads (`geometry.role_for`) — so all 176 existing
    call sites keep their answer.

    **The lead has one author.** With a sequence, its page one names the item that opens the paper;
    the heuristic below is only the fallback. A sequence whose page one names an item this material
    does not carry is refused by name rather than ignored (Q103 §1).

    `pin` is the owner's exception for **this** edition (`intent.pin`): the story that leads and the
    stories that must print. It outranks the sequence; what it displaced is `Lead.overridden`. A pin
    that cannot be honoured raises `PinRefused` with its three names, never a quiet fallback.
    """
    # Imported here: `placement` reads this module for the per-page rules, so the arrow is local.
    from app.composition.intent.placement import pages_of, place_item

    # One normalisation, before anything reads a body: a media item's own `image` is a source
    # picture, and the contract, the plan and the ledger must see the same blocks (`TASK-DK0305`).
    material = with_media_art(material)
    items = list(material.get("items") or ())
    if not items:
        raise ContractError("no items in the material: nothing to compose")

    heuristic = _choose_lead(items)
    lead_index = heuristic
    overridden: Mapping[str, Any] | None = None
    ids = [str(row.get("id")) for row in items]
    opened = None if sequence is None else sequence.opening_item
    # A pin names the ITEM, not the version (TASK-DK0334): `pin.resolve` names today's story.
    if pin is not None and not pin.at:
        raise ContractError("a pin reaches the contract without the edition it decided (`at`)")
    drift: Finding | None = None
    if pin is not None:
        item_ids = [str(r.get("item_id") or r.get("id")) for r in items]
        pin, drift = resolve(pin, ids=ids, item_ids=item_ids, stories=stories_of(items))
    pinned = None if pin is None else pinned_lead(ids, pin=pin, stories=stories_of(items))
    if pinned is not None:
        # The documented authority wins, and the answer it displaced is named rather than dropped.
        # A sequence may not override a pin: the sequence's own answer, or the heuristic's when it
        # supplied none, is what the record says the pin overrode (TASK-DK0326 falsifier 2).
        lead_index = ids.index(pinned)
        displaced = opened if opened is not None else str(items[heuristic].get("id"))
        if displaced != pinned:
            overridden = {
                "code": "sequence" if opened is not None else "most-paragraphs",
                "item": displaced,
            }
    elif opened is not None:
        found = next((i for i, row in enumerate(items) if str(row.get("id")) == opened), None)
        if found is None:
            raise ContractError(f"the sequence opens page one on {opened!r}, which has no item")
        lead_index = found
        if found != heuristic:
            overridden = {
                "code": "most-paragraphs",
                "item": str(items[heuristic].get("id")),
            }
    envelope = items[lead_index]
    heights = _keyed_heights(heights, str(envelope.get("id")))
    # The profile is a reading of this material, so it is taken here rather than threaded in:
    # one author of "quotable", no caller to forget (`harness-local/answers.md`, Q85). The import
    # is local because `intent/profile.py` imports this module for the figure's salience rule.

    # Same seam, one pass up: `pages` reaches `archetypes`, which imports this module for the page
    # floor, so the role rules come in locally. The schedule is a plan of content pages only: the
    # contract appends the back page itself, and a page past the schedule is a continuation.
    # Q90 §1: the sequence proposes a role **per item**; the paginator chooses what a fitted page
    # carries. The proposal binds to the item the planned page is named for, and only the page
    # that opens that item may carry it — a continuation of the lead has no proposal of its own
    # and is a reading page unless its own material earns better. The reserve for cutting follows
    # the same fact, and only page one is ever cut for a proposal: every later page is a
    # continuation until the paginator prints a second item.
    lead_id = str(envelope.get("id"))
    proposed = {
        page.items[0]: page.role
        for page in (sequence.pages if sequence is not None else ())
        if page.items
    }.get(lead_id)
    roles = (proposed,) if proposed else ()
    body = _body(envelope)
    # The lead is a media item on a day of video: it places like any other media row (`DK0305`).
    if (
        not _paragraphs(body)
        and not any(block.get("kind") == "image" for block in body)
        and str(envelope.get("kind") or "") not in MEDIA_KINDS
    ):
        if pinned is not None:
            # The pin cannot be honoured, and the two names are the point: the pin, and the field
            # the material offers instead.
            raise PinRefused(
                "lead",
                pinned,
                pin.at if pin else "",
                {"why": "no-blocks-to-print"},
                stories_of(items).get(pinned),
            )
        raise ContractError(f"item {envelope.get('id')!r} has no paragraph blocks to print")

    # A story prints whole or it is held (TASK-DK0300). Each story is placed ONCE, at the page it
    # would occupy: a placement that does not fit whole is discarded whole and recorded with the
    # cost it needed. Nothing is measured at one offset and placed at another - roles are keyed by
    # edition position, so that would be a measurement of a different paper.
    budget = MAX_EDITION_PAGES - 1  # the close page is the edition's, not a story's
    ranked = [lead_index, *(index for index in range(len(items)) if index != lead_index)]
    # The owner's reservations come before the material's fill: a must-print story that is placed
    # last is a story that gets what is left, which is the same defect as holding it.
    ranked = order(ranked, pin=pin, ids=ids)
    pages: list[Page] = []
    unit_findings: list[Finding] = []
    held_extra: list[Held] = []
    held_indices: list[int] = []
    printed_items: list[int] = []
    units: list[tuple[Any, list[Page]]] = []
    item_devices: dict[str, Mapping[str, Device]] = {}
    first_unit: Any = None
    placed: Any = None
    passed_over: list[int] = []
    for index in ranked:
        first = not printed_items
        # The pages the edition already prints are the pages this story would land on, and every
        # record it earns names them: one placement, one envelope (TASK-DK0300).
        offset = len(pages)
        unit = place_item(
            items[index],
            _body(items[index]),
            items,
            index,
            material,
            shape=shape,
            heights=heights,
            image_shapes=image_shapes,
            device_heights=device_heights,
            rendered_pages=rendered_pages,
            roles=roles if index == lead_index else (),
            sequence=sequence,
            offset=offset,
        )
        if first_unit is None:
            first_unit = unit
        rows, records = pages_of(
            unit,
            offset=offset,
            sequence=sequence,
            proposed=proposed if index == lead_index else None,
        )
        cost = len(rows)
        remaining = budget - offset
        if cost > remaining:
            # It does not fit where it would have gone. The placement is dropped whole: no page,
            # no record, no device, and the hold states the cost it needed.
            row = items[index]
            held_extra.append(
                held_needs_block(
                    item=str(row.get("id")),
                    title=str(row.get("title") or ""),
                    blocks=len(_paragraphs(_body(row))),
                    pages=cost,
                    budget=MAX_EDITION_PAGES,
                    remaining=remaining,
                    passed_over=passed_over,
                )
            )
            held_indices.append(index)
            passed_over.append(index)
            continue
        if first:
            placed = unit
        pages.extend(rows)
        # Every record a placed story earned, named in the edition's numbering by `pages_of`:
        # one list, so no story's records can be appended where they were written and name a
        # page another story prints on (TASK-DK0300).
        unit_findings.extend(records)
        printed_items.append(index)
        units.append((unit, rows))
        printed_names = frozenset(name for page in unit.pages for name, _px in page.repeats)
        item_devices[str(items[index]["id"])] = {
            "figure": _as_placed(unit.figure, printed_names, "figure"),
            "pull_quote": _as_placed(unit.quote, printed_names, "pull_quote"),
        }

    # A pin the paginator could not honour refuses here, with its three names, before the contract
    # states a paper that quietly dropped it (TASK-DK0326 falsifiers 3-4, TASK-DK0333).
    enforce(pin, ids=ids, printed_items=printed_items, pages=pages, held=held_extra, items=items)

    if placed is None:
        # No story fits whole: the edition prints no story and says so. A paper that cuts one to
        # fit would be showing an unfinished article, which is the thing the rule forbids.
        placed = first_unit
    elif printed_items[0] != lead_index:
        # The Contract states the item that leads it: a story that could not finish is not the lead.
        lead_index = printed_items[0]
        envelope = items[lead_index]
        lead_id = str(envelope.get("id"))
        # A lead the edition could not print at all still names the story it opens on, and the
        # record says the cost it needed (TASK-DK0300).

    under_floor = (
        Finding(
            "edition.under-floor",
            {
                "pages": len(pages),
                "floor": MIN_EDITION_PAGES,
                "items": len(printed_items),
                "why": "the material is this thin: the edition is not padded by repeating stories",
            },
        )
        if len(pages) < MIN_EDITION_PAGES
        else None
    )

    page_box = placed.box
    found = placed.found
    # Every item's exclusions, and every item's accounting: a unit's blocks are only accounted for
    # against that unit's own segmentation (TASK-DK0291).
    exclusions = tuple(row for unit, _pages in units for row in unit.exclusions)
    shapes_for_item = placed.shapes
    chosen_figure, chosen_quote = placed.figure, placed.quote
    fitted = placed.pages
    repeats_placed = frozenset(name for page in fitted for name, _px in page.repeats)
    devices: dict[str, Device] = {
        "figure": _as_placed(chosen_figure, repeats_placed, "figure"),
        "pull_quote": _as_placed(chosen_quote, repeats_placed, "pull_quote"),
        # There is no `plate` device. The front page's plate is a body picture row, flagged on the
        # row and drawn by the one picture path; a second statement about which picture leads could
        # only disagree with the row that prints (it pointed at the item's metadata image, which on
        # a sponsor-carrying article is the advertiser's strip). One author, one drawing path.
    }
    single_page = len(pages) == 1
    # Where the break falls is a decision about the page, not a fragment printed on
    # it; it gets the same structured reason but it has nothing of its own to print.
    structure: dict[str, Device] = {
        "continuation": Device(
            used=not single_page,
            # Not a cause: this says only that the edition runs past one page. Why the break fell
            # where it did is a fact about each page (`break.*`/`page.*`), and the claim built from
            # those pages names the cause when every one of them agrees (claims.continuation_cause).
            # A derived word here was a second author for that claim, and it said "capacity" on
            # editions that broke for a deferred picture, a widow or a section start (Q82 §4).
            reason=Reason(
                "structure",
                "continuation.multi-page"
                if not single_page
                else "continuation.not-enough-substance",
                {
                    "blocks": len(body),
                    "pages": len(pages),
                    "content_h": round(page_box.content_h, 1),
                },
            ),
        )
    }

    held = tuple(
        Held(
            item=str(other["id"]),
            title=str(other.get("title") or ""),
            reason=Reason(
                "held",
                "held.not-in-this-edition",
                {"blocks": len(_paragraphs(_body(other))), "order": index},
            ),
        )
        for index, other in enumerate(items)
        if index not in printed_items and index not in held_indices
    )
    held = tuple(sorted([*held_extra, *held], key=lambda row: row.item))

    # A close page must spend or fold. A one-page edition has no close page: the story ends and the
    # paper ends - unless a story was held, because a held story has to be stated somewhere and the
    # close page is its place (TASK-DK0300: "a story is held" implies a reader can see it).
    close_carried: list[str] = ["held"] if held else []
    if len(pages) > 1 or held:
        close_carried.extend(["counts", "archive"])
        pages.append(
            Page(
                number=len(pages) + 1,
                role="close",
                item=lead_id,
                reason=Reason(
                    "page",
                    "page.close",
                    {"held": len(held), "pages": len(pages)},
                ),
                note=None,
            )
        )
        closing = [
            Finding(
                "close.spent",
                {"carried": close_carried, "held": len(held), "edition_pages": len(pages) - 1},
            )
        ]
    else:
        closing = [
            Finding(
                "close.folded",
                {
                    "pages": len(pages),
                    "blocks": len(body),
                    "why": "the edition ends with the story",
                },
            )
        ]
        if held:
            # A held list never costs a page. If there is no page to spend, it is not printed,
            # and the fact that it was omitted is recorded rather than hidden.
            closing.append(
                Finding(
                    "held.omitted-for-space",
                    {
                        "rows": [row.title for row in held],
                        "would_need_px": round(furniture.capacity_for(page_box, "front"), 1),
                        "why": "no page has space to fill after the story ends",
                    },
                )
            )

    # A page is unbalanced when the body is set narrower than the box it sits in, and the
    # comparison is against the width the body **draws** at, not `text_w`. `text_w` and `content_w`
    # are equal on every box this engine builds (A4 657.6/657.6, phone 358/358), so the old guard
    # could never be true (TASK-DK0328). `furniture.page_grid` is the same author the plan asks for
    # `pages[].grid`, so the finding and the grid cannot disagree about a page's measure.
    unbalanced = []
    for page in pages:
        if page.role == "close":  # the edition's page, not a story's: it carries only the list
            continue
        drawn = furniture.page_grid(page_box, page.role, page.number).measure_w
        if drawn >= page_box.content_w - 1:
            continue
        unbalanced.append(
            Finding(
                "page.unbalanced",
                {
                    "page": page.number,
                    "measure_px": round(drawn, 1),
                    "content_px": round(page_box.content_w, 1),
                    "remainder_px": round(page_box.content_w - drawn, 1),
                    "why": "the body does not fill the content box; nothing is designed for it",
                },
            )
        )
    return Contract(
        material_sha256=material_sha256(material),
        lead=Lead(
            item=str(envelope["id"]),
            title=str(envelope.get("title") or ""),
            # The owner's pin, when there was one; the sequence's answer, when it supplied one; the
            # heuristic's otherwise. The code says which, so an archived edition states who decided
            # the lead rather than leaving it to be inferred from the contract's age (Q103 §1).
            reason=pin.record("lead", str(envelope["id"]))
            if pin is not None and pinned is not None
            else Reason(
                "source" if opened is not None else "lead",
                "sequence" if opened is not None else "lead.most-paragraphs",
                {"page_one": opened}
                if opened is not None
                else {
                    "order": lead_index,
                    "paragraphs": len(_paragraphs(body)),
                    "of_items": len(items),
                },
            ),
            overridden=overridden,
        ),
        pages=page_pins(pages, pin=pin),
        item_devices=item_devices or {lead_id: devices},
        structure=structure,
        held=held,
        constraints=CONSTRAINTS,
        source=material,
        box=page_box,
        heights={
            index: row.height
            for index, row in enumerate(
                page_items(body, page_box, (heights or {}).get(lead_id), shapes_for_item)
            )
        },
        findings=(
            *([drift] if drift is not None else []),
            *unit_findings,
            *closing,
            *unbalanced,
            *([under_floor] if under_floor is not None else []),
        ),
        segmentation=found,
        # One segmentation per story, from the unit that placed it: the pages of an edition of
        # several stories ask their own, never the lead's (TASK-DK0300).
        segmentations={str(unit.envelope.get("id")): unit.found for unit, _pages in units},
        exclusions=exclusions,
        unresolved=settled(found.gaps, held_blocks_of(exclusions)),
        short_blocks=short_blocks(body),
        identity_uncertain=found.identity_uncertain,
        sequence=sequence,
        schedule=roles,
        accounting=_edition_accounting(units),
    )


def _page_role(
    page: Any,
    material: Any,
    sequence: Any,
    proposed: str | None,
    first_printed: int,
) -> tuple[str, Reason | None, Reason | None]:
    """The role this fitted page carries, what it earned, and the refusal when it could not.

    No sequence: the front/reading rule, exactly as before (`geometry.role_for`). With one: the
    proposal for the item is re-asked of the page's **own** blocks — its own pictures, its own
    quotation, its own figures — so a page is never labelled for material it does not print
    (Q90 §1). Only the page that opens the item can *carry* the proposal: its neighbours were cut
    against the reading page's reserve, and a role that reserves more would print taller than its
    box. The question is still asked of every page that prints the item, because the refusal is
    the record of what the sequence wanted and this page lacked — the second half of a long story
    is asked for a feature and reads, saying it has neither a picture nor a quotation (Q98 §3).

    `material` is the page's own material, scoped and drawn on its own box by the caller that
    knows both (`archetypes.page_material`): the page-scale bar a role reads is the box's, so it
    cannot be built here where the box is unknown (TASK-DK0337).
    """
    from app.composition.intent.archetypes import CLOSE, EARNED, FRONT, READING, revalidate

    if sequence is None or sequence.voice is None:
        return role_for(page.number), None, None
    if proposed is None:
        # The sequence did not plan a page that opens this material: page one is the front and the
        # rest read, exactly as the fallback names them. Recorded as no proposal rather than as a
        # role chosen silently (`role_for`'s own rule for a page past the schedule's end).
        return role_for(page.number), None, None
    role, refused = revalidate(proposed, material, sequence.voice)
    if first_printed not in page.blocks:
        return READING, None, refused
    # `front` is a positional claim and `reading`/`close` are the fallbacks: the role a material
    # carried is the only one that was *earned* by what the page prints.
    earned = (
        Reason(
            "page",
            EARNED,
            {"role": role, "because": material.as_dict()},
        )
        if role == proposed and role not in (FRONT, READING, CLOSE)
        else None
    )
    return role, earned, refused


def _edition_accounting(
    units: Sequence[tuple[Any, Sequence[Page]]],
) -> dict[str, dict[str, int]]:
    """Per kind: source, printed and excluded, summed over items, each against its own segments."""
    total: dict[str, dict[str, int]] = {}
    for unit, unit_pages in units:
        for kind, row in closes(unit.found, unit_pages).items():
            here = total.setdefault(kind, {"source": 0, "printed": 0, "excluded": 0})
            for key in ("source", "printed", "excluded"):
                here[key] += row[key]
    return total


def reconciled(
    contract: Any, *, plan: Mapping[str, Any] | None = None, drawn: Mapping[str, Any] | None = None
) -> list[Finding]:
    """Every item's ledger against that item's pages — and its own rows of the plan.

    An edition of several items is several ledgers (TASK-DK0291): one ledger reconciled against the
    whole plan compares item A's blocks with item B's pages and invents both a drop and a duplicate.
    The plan is cut the same way, by page number, so each item is compared with what it printed.
    """
    from app.composition.intent.ledger import emission_ledger, reconcile  # local: ledger imports us

    findings: list[Finding] = []
    items = list(
        dict.fromkeys(
            placed.item or contract.lead.item
            for page in contract.pages
            for placed in page.placements
        )
    )
    for item in items:
        # Per placement: a page may hold two pieces, and each is reconciled against its own body
        # (TASK-DK0341). One placement a page makes this the walk it has always been.
        mine = [
            page
            for page in contract.pages
            if any((placed.item or contract.lead.item) == item for placed in page.placements)
        ]
        numbers = {page.number for page in mine}
        blocks = {
            i
            for page in mine
            for placed in page.placements
            if (placed.item or contract.lead.item) == item
            for span in placed.ranges
            for i in range(span.start, span.end)
        }
        own = None
        if plan is not None:
            own = {
                **plan,
                "pages": [row for row in plan.get("pages") or () if row.get("number") in numbers],
                "held": [],
                "unresolved": [
                    row
                    for row in plan.get("unresolved") or ()
                    if row.get("at") is not None and row.get("at") in blocks
                ],
            }
        findings.extend(reconcile(emission_ledger(contract, item), plan=own, drawn=drawn))
    return findings


def picture(block: Mapping[str, Any]) -> bool:
    """A source block that is a picture with somewhere to fetch it from: the audit's one test."""
    return block.get("kind") == "image" and bool(block.get("url"))


def check_contract(contract: Contract, material: Mapping[str, Any]) -> list[Finding]:
    """Every way the pages stop mapping to the source. Empty means traceable."""
    findings: list[Finding] = []
    items = {str(envelope["id"]): envelope for envelope in material.get("items") or ()}
    envelope = items.get(contract.lead.item)
    if envelope is None:
        return [Finding("range.item-not-in-source", {"item": contract.lead.item})]

    bodies = {str(row["id"]): _body(row) for row in material.get("items") or ()}
    for page in contract.pages:
        # A page's ranges index ITS item's body (`Page.item`). Checked against the lead's, the pages
        # of a second item reported range.* findings about text they never claimed (TASK-DK0291).
        page_item = page.item or contract.lead.item
        body = bodies.get(page_item, [])
        source_pictures = _pictures(body)
        for span in page.ranges:
            if not (0 <= span.start < span.end <= len(body)):
                findings.append(
                    Finding(
                        "range.out-of-source",
                        {"page": page.number, "item": page_item, **span.as_dict()},
                    )
                )
                continue

        for passage in page.passages:
            expected = [
                str(block.get("text") or "")
                for block in body[passage.range.start : passage.range.end]
                if block.get("kind") == "paragraph"
            ]
            if len(passage.texts) != len(expected):
                findings.append(
                    Finding(
                        "range.length-mismatch",
                        {"page": page.number, "item": page_item, "range": passage.range.as_dict()},
                    )
                )
            for text in passage.texts:
                if text not in expected and text:
                    findings.append(
                        Finding(
                            "range.text-not-in-source",
                            {"page": page.number, "item": page_item, "text": text[:60]},
                        )
                    )

        for url in page.pictures:
            if url not in source_pictures:
                findings.append(
                    Finding(
                        "range.picture-not-in-source",
                        {"page": page.number, "item": page_item, "url": url},
                    )
                )

    # The tail is per item too: `printed`, `exclusions` and the body all belong to ONE item, and
    # mixing them is how block 0 of two items read as one block printed twice (TASK-DK0291).
    continued = continued_blocks(contract)
    held = {row.item for row in contract.held}  # printed, excluded, held: the third state
    per_item: dict[str, list[int]] = {}
    for page in contract.pages:
        # The close page belongs to the edition, not to a story's body: it carries the held list and
        # no block, so counting it as a page of its item made a story held whole read as printed
        # with nothing drawn, and `body.omitted` named every block of it (TASK-DK0300).
        if not page.blocks:
            continue
        page_item = page.item or contract.lead.item
        rows = per_item.setdefault(page_item, [])
        for span in page.ranges:
            rows.extend(range(span.start, span.end))

    for item_id, source in bodies.items():
        # A device's range is unit-local (`devices.BlockRange`): every device this item chose must
        # point inside this item's body, or a page prints one item's quote under another's head.
        for name, device in contract.devices_of(item_id).items():
            payload = device.payload
            span = getattr(payload, "range", None)
            if span is not None and not (0 <= span.start < len(source)):
                findings.append(
                    Finding(
                        "range.device-not-in-source",
                        {"item": item_id, "device": name, "block": span.start},
                    )
                )
        if item_id not in per_item or item_id in held:
            continue
        rows = per_item[item_id]
        duplicates = sorted(
            {index for index in rows if rows.count(index) > 1 and index not in continued}
        )
        if duplicates:
            findings.append(Finding("body.duplicated", {"item": item_id, "blocks": duplicates}))
        # A block is printed or it is excluded with a reason. Anything else is a silent drop.
        excluded = {
            index
            for row in contract.exclusions
            if (row.item or contract.lead.item) == item_id
            for index in row.blocks
        }
        both = sorted(set(rows) & excluded)
        if both:
            findings.append(Finding("body.excluded-and-printed", {"item": item_id, "blocks": both}))
        missing = sorted(set(range(len(source))) - set(rows) - excluded)
        if missing:
            findings.append(Finding("body.omitted", {"item": item_id, "blocks": missing}))
        in_source = sum(1 for at, row in enumerate(source) if picture(row) and at not in excluded)
        drawn = sum(1 for at in rows if at < len(source) and picture(source[at]))
        if drawn != in_source:
            findings.append(
                Finding(
                    "range.picture-count",
                    {"item": item_id, "printed": drawn, "in_source": in_source},
                )
            )
    return findings
