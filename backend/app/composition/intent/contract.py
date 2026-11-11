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

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Final

from app.composition.intent import furniture
from app.composition.intent.boundaries import split_at_boundaries
from app.composition.intent.devices import (
    BlockRange,
    Device,
    figure,
    quote,
)
from app.composition.intent.devices import (
    Figure as Figure,
)
from app.composition.intent.devices import (
    Sentence as Sentence,
)
from app.composition.intent.folding import earn_pages, stated_pages
from app.composition.intent.furniture import role_for
from app.composition.intent.geometry import PageBox, box
from app.composition.intent.heads import head_rule, page_heads, prints_the_deck
from app.composition.intent.holds import held_blocks_of, holds, settled
from app.composition.intent.material_digest import material_sha256
from app.composition.intent.pagination import (
    Item,
    estimate_height,
    paginate,
    relocated,
)
from app.composition.intent.segments import (
    Exclusion,
    Gap,
    Segment,
    Segmentation,
    ShortBlock,
    is_substantive,
    own_title,
    segment,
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
class Lead:
    """The item that opens the paper, and where that choice came from.

    Two rules can name the lead: the sequence's page one, when a sequence was supplied, and the
    most-paragraphs heuristic (`_choose_lead`) when it was not. **The sequence wins**, and when the
    two disagreed `overridden` records the heuristic's pick — a silent override is a third author,
    a recorded one is the sentence a reviewer can read (`harness-local/answers.md`, Q103 §1).
    """

    item: str
    title: str
    reason: Reason
    #: The heuristic's answer when the sequence's page one named a different item, and `None` when
    #: they agreed or no sequence was supplied. Absent from `as_dict` in those cases, so a contract
    #: built with no sequence is byte-identical to the one this engine produced before (Q103 §1).
    overridden: Mapping[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        row: dict[str, Any] = {
            "item": self.item,
            "title": self.title,
            "reason": self.reason.as_dict(),
        }
        if self.overridden is not None:
            row["overridden"] = dict(self.overridden)
        return row


@dataclass(frozen=True)
class Passage:
    """A run of paragraph blocks shown on one page, with the text it shows."""

    range: BlockRange
    texts: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {"range": self.range.as_dict(), "texts": list(self.texts)}


@dataclass(frozen=True)
class Page:
    """One page of the slice: what it prints, and why it prints that."""

    number: int
    role: str
    reason: Reason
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

    @property
    def fits(self) -> bool:
        return self.overflow_px <= 0.5

    def as_dict(self) -> dict[str, Any]:
        return {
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
            "identity": [row.as_dict() for row in self.identity],
        }


@dataclass(frozen=True)
class Held:
    """An item this slice did not print, named rather than dropped."""

    item: str
    title: str
    reason: Reason

    def as_dict(self) -> dict[str, Any]:
        return {"item": self.item, "title": self.title, "reason": self.reason.as_dict()}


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
    devices: Mapping[str, Device]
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
    measured = heights or {}
    shapes = image_shapes or {}
    items: list[Item] = []
    for index, block in enumerate(body):
        kind = str(block.get("kind") or "")
        rows = len(block.get("items") or ()) if kind == "list" else 0
        text = str(block.get("text") or "")
        # A measured height is what the block costs the page: its box and the margins that
        # separate it from its neighbours, which the probe reads from the style sheet. The
        # estimate adds `para_gap` for the same reason. Both are what the page spends, so the
        # paginator compares like with like.
        gap = 0.0 if kind == "image" else box.para_gap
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
                lines=max(1, round((height - gap) / box.line_px)) if kind != "image" else 0,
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


def build_intent(
    material: Mapping[str, Any],
    *,
    shape: str = "a4",
    heights: Mapping[int, float] | None = None,
    image_shapes: Mapping[str, Mapping[int, tuple[int, int]]]
    | Mapping[int, tuple[int, int]]
    | None = None,
    device_heights: Mapping[str, float] | None = None,
    rendered_pages: Mapping[str, float] | None = None,
    sequence: Any = None,
) -> Contract:
    """Read the frozen material, then paginate it by capacity for one page format.

    `heights` carries measured block heights (the probe's numbers); without it the paginator's
    estimate stands and the caller re-measures: measure → place → re-measure. `rendered_pages` is
    the whole-page re-measure, keyed by `folding.candidate_key`; the fold pass decides a merge on
    it, and this file only hands it on.

    `sequence` is the plan from `pages.plan_sequence` (pass 3): it says what each page is *for*,
    and every page is cut against the capacity its role leaves and takes that role for its
    position. Without it the paginator is the one this engine printed before roles existed — page
    one is the front and every page after it reads (`geometry.role_for`) — so all 176 existing
    call sites keep their answer.

    **The lead has one author.** With a sequence, its page one names the item that opens the paper;
    the heuristic below is only the fallback. A sequence whose page one names an item this material
    does not carry is refused by name rather than ignored (Q103 §1).
    """
    items = list(material.get("items") or ())
    if not items:
        raise ContractError("no items in the material: nothing to compose")

    heuristic = _choose_lead(items)
    lead_index = heuristic
    overridden: Mapping[str, Any] | None = None
    opened = None if sequence is None else sequence.opening_item
    if opened is not None:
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
    # The profile is a reading of this material, so it is taken here rather than threaded in:
    # one author of "quotable", no caller to forget (`harness-local/answers.md`, Q85). The import
    # is local because `intent/profile.py` imports this module for the figure's salience rule.
    from app.composition.intent.profile import profile_material

    lead_profile = profile_material(material)[str(envelope.get("id"))]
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
        page.items[0]: page.role for page in (sequence.pages if sequence is not None else ())
        if page.items
    }.get(lead_id)
    roles = (proposed,) if proposed else ()
    body = _body(envelope)
    if not _paragraphs(body):
        raise ContractError(f"item {envelope.get('id')!r} has no paragraph blocks to print")

    page_box = box(shape)
    # One payload is not one story: find the pieces first, then place what prints.
    # Shapes may arrive per item (from a DOM measurement) or flat (from a test). Normalise once.
    shapes_for_item: Mapping[int, tuple[int, int]] = {}
    if image_shapes:
        if all(isinstance(key, str) for key in image_shapes):
            shapes_for_item = dict(image_shapes.get(str(envelope["id"]), {}))  # type: ignore[arg-type]
        else:
            shapes_for_item = dict(image_shapes)  # type: ignore[arg-type]
    found = segment(
        body,
        item_title=str(envelope.get("title") or ""),
        other_titles=[
            (str(other["id"]), str(other.get("title") or ""))
            for position, other in enumerate(items)
            if position != lead_index
        ],
        image_shapes=shapes_for_item,
        page_h=page_box.page_h,
        content_w=page_box.content_w,
    )
    exclusions = found.excluded()
    excluded = {index for row in exclusions for index in row.blocks}
    # One call, two views: what prints, and what every block costs (a second call to `page_items`
    # would be a second author for one list).
    paged = page_items(body, page_box, heights, shapes_for_item)
    printable = [item for item in paged if item.block not in excluded]
    # A section mark that introduces the next piece keeps with it: the paginator may not end a
    # page on one (`Item.keep_with_next`). One rule for "this mark is a lead-in", the same one
    # that decides it prints no opener of its own.
    lead_in = {
        row.start
        for position, row in enumerate(found.segments)
        if collapses_into_next(found.segments, position)
    }
    if lead_in:
        printable = [
            replace(item, keep_with_next=True) if item.block in lead_in else item
            for item in printable
        ]
    if not printable:
        raise ContractError("every block was excluded: there is nothing to print, which is no page")
    owner = {
        index: _story_key(row, lead_title=str(envelope.get("title") or ""))
        for row in found.segments
        for index in row.blocks
    }
    heights_by_block = {item.block: item.height for item in paged}
    # A display repeat is chosen from the blocks that print, before any page is cut: its
    # choice must not depend on where a page break falls. Then it is placed as a block, so the
    # page that carries it pays for it. Choosing it afterwards (`shown`, the pages' ranges) is
    # how a 125px pull quote came to print on a page that had no room for one.
    spans = [BlockRange(item.block, item.block + 1) for item in printable]
    chosen_figure = _with_height(figure(body, spans), "figure", page_box, device_heights)
    claimed = (
        {chosen_figure.payload.range.start}
        if chosen_figure.used and chosen_figure.payload
        else set()
    )
    chosen_quote = _with_height(
        quote(
            lead_profile,
            item=str(envelope.get("id")),
            body=body,
            spans=spans,
            claimed=claimed,
        ),
        "pull_quote",
        page_box,
        device_heights,
    )
    fit = paginate(
        _with_devices(printable, {"figure": chosen_figure, "pull_quote": chosen_quote}),
        page_box,
        roles=roles, owner=owner,
    )
    # A boundary inside a page starts a new page, and the page numbers move with it: the findings
    # are renamed here, so a record written before the split names the page the artifact prints.
    split = split_at_boundaries(
        fit.pages,
        owner=owner,
        heights=heights_by_block,
        box=page_box,
        findings=fit.findings,
        roles=roles,
    )
    # A boundary does not buy a sheet: fold or hold what cannot fill one, and decide a fold on the
    # height the browser drew for this candidate (`rendered_pages`). The pages are stated as they
    # will print first, keyed by number, because a height is evidence only for the page it measured
    # (Q47 #1): the key binds the material, the fragments, the devices, the role and the furniture.
    #
    # The head rule is a function of a page's **blocks**, never of its number: a fold renumbers, and
    # a head looked up by number is the removed page's (Q108 §1). The cut pages are stated first so
    # a fold candidate has somewhere to start; `PageIdentity.merged_with` recomputes it over the
    # merged rows, and the finished pages below are stated again from the blocks they hold.
    envelope_deck = str(envelope.get("deck") or "")

    def piece_of(blocks: Sequence[int]) -> Any:
        """The piece these blocks open: the page's own material, never the page's number."""
        return _page_segment(found, _identity_block(found, blocks, body))

    def runs_of(blocks: Sequence[int]) -> tuple[tuple[int, int], ...]:
        return tuple((run.start, run.end) for run in _runs(blocks))

    rule = head_rule(
        body=body,
        piece_of=piece_of,
        deck=envelope_deck,
        byline=str(envelope.get("byline") or ""),
    )

    def heads_for(pages: Sequence[Any]) -> dict[int, tuple[bool, tuple[str, str, str]]]:
        """Each page's head, and whether it opens its piece, from the blocks that page holds."""
        return page_heads(
            pages, rule=rule, piece_of=piece_of, runs_of=runs_of, body=body, roles=roles
        )

    stated = stated_pages(
        split,
        body=body,
        starts=frozenset(row.start for row in found.segments),
        box=page_box,
        heads=heads_for(split.pages),
        head_of=rule,
        roles=roles,
    )
    earned = earn_pages(
        split,
        owner=owner,
        box=page_box,
        rendered_pages=rendered_pages,
        page_identities=stated,
        roles=roles,
    )
    # A continuation's two pages are the pages its block prints on, resolved against the finished
    # artifact: a boundary split can move one half without the other, and a shifted page number
    # would then name a page the paragraph is not on.
    relocated_findings = relocated(earned.findings, earned.pages)
    fitted = earned.pages
    # The head of the **finished** page: the fold has merged, removed and renumbered, and a head
    # is a fact about the blocks the page now holds (Q108 §1).
    final_heads = heads_for(fitted)
    # Held pages: the blocks are out of the paper, so they are exclusions with a reason — decided
    # against the pages that print, so a block the fold kept elsewhere is never held as well.
    page_findings, held = holds(relocated_findings, fitted)
    held_blocks = sorted(held)
    if held_blocks:
        exclusions = exclusions + tuple(
            Exclusion(
                kind=str(getattr(found.owner(block), "kind", "other")),
                start=block,
                end=block + 1,
                reason=Reason(
                    "exclusion",
                    "segment.held",
                    {
                        "block": block,
                        "why": "furniture thinner than a page, with no page of its kind to join",
                    },
                ),
                # A held page is cross-edition accounting, not a boundary inside one item's
                # text (Q84): the evidence is the holding, and it carries the surviving word.
                evidence=Reason("exclusion", "segment.held", {"block": block}),
            )
            for block in held_blocks
        )
        excluded = excluded | set(held_blocks)

    # A page whose picture the paginator deferred prints without it: both finding lists name the
    # same code, so one comprehension reads them together rather than two copies of one rule.
    deferred = {
        int(finding.params["block"])
        for finding in (*fit.findings, *page_findings)
        if finding.code == "pagination.picture-deferred" and "block" in finding.params
    }
    first_printed = printable[0].block
    pages: list[Page] = []
    for page in fitted:
        runs = _runs(page.blocks)
        # The page's **own** material decides its role (Q90 §1). The proposal reaches only the page
        # that opens the item it was made for; every other page of that item is a continuation,
        # and a continuation is a reading page. A proposal this page cannot carry falls back to
        # `reading` with `page.refused` naming what it wanted and what this page had.
        role, earned, refused = _page_role(
            page, runs, sequence, proposed, first_printed, lead_profile, body
        )
        span = BlockRange(page.blocks[0], page.blocks[-1] + 1)
        identity_block = _identity_block(found, page.blocks, body)
        opens, head = final_heads[page.number]
        pages.append(
            Page(
                number=page.number,
                role=role,
                refused=refused,
                proposed=proposed if first_printed in page.blocks else None,
                earned=earned,
                opens=opens,
                head=head,
                reason=page.reason,
                blocks=tuple(page.blocks),
                ranges=runs,
                passages=tuple(passage for run in runs for passage in _paragraph_ranges(body, run)),
                pictures=tuple(url for run in runs for url in _pictures_in(body, run)),
                picture_boxes=page.pictures,
                deferred_blocks=tuple(block for block in page.blocks if block in deferred),
                repeats=page.repeats,
                jump_head=None
                if page.number == 1
                else f"continued from page {page.number - 1} · block {span.start}",
                used_px=page.used_px,
                overflow_px=page.overflow_px,
                shrunk=page.shrunk,
                segment=_page_segment(found, identity_block),
                identity_block=identity_block,
                identity=_page_identity(found, page.blocks),
            )
        )
    # A page that prints two pieces of material says so, with the blocks each one owns. The
    # reader meets the second one at its opener, not under the first one's name.
    mixed = [
        Finding(
            "identity.mixed",
            {
                "page": page.number,
                "first_block": page.identity_block,
                "titles": [
                    {"title": own_title(row), "start": row.start, "end": row.end}
                    for row in page.identity
                ],
            },
        )
        for page in pages
        if len(page.identity) > 1
    ]
    # Two openers in a row say one thing twice: a section mark that the next piece follows at
    # once prints no opener of its own, and the collapse is recorded.
    repeated_opener = [
        Finding(
            "opener.repeated",
            {
                "page": page.number,
                "block": piece.start,
                "title": own_title(piece),
                "kept": own_title(found.segments[segment_index(found, piece) + 1]),
            },
        )
        for page in pages
        for piece in page.identity[1:]
        if redundant_opener(found.segments, segment_index(found, piece))
    ]
    # The front page's deck against its own rows: a sentence the page already prints as a note
    # is not printed twice. The note keeps its place in the reading flow; the deck, which is a
    # label the page would borrow for the story, is what gives way.
    repeated_deck = [
        Finding(
            "deck.repeated-in-note",
            {
                "page": page.number,
                "block": block,
                "chars": len(str(envelope.get("deck") or "")),
                "why": "the page already prints this sentence as a note; a credit is not a deck",
            },
        )
        for page in pages
        if page.role == "front"
        for block in [
            next(
                (
                    index
                    for span in page.ranges
                    for index in range(span.start, span.end)
                    if prints_the_deck(
                        str(envelope.get("deck") or ""),
                        body[index].get("kind"),
                        body[index].get("text"),
                    )
                ),
                None,
            )
        ]
        if block is not None
    ]
    placed = frozenset(name for page in fitted for name, _px in page.repeats)
    devices: dict[str, Device] = {
        "figure": _as_placed(chosen_figure, placed, "figure"),
        "pull_quote": _as_placed(chosen_quote, placed, "pull_quote"),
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
        if index != lead_index
    )

    # A close page must spend or fold. A one-page edition has no close page: the story ends
    # and the paper ends. A close page that exists carries something a reader could keep.
    close_carried: list[str] = ["held"] if held else []
    if len(pages) > 1:
        close_carried.extend(["counts", "archive"])
        pages.append(
            Page(
                number=len(pages) + 1,
                role="close",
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

    unbalanced = [
        Finding(
            "page.unbalanced",
            {
                "page": page.number,
                "column_px": round(page_box.text_w, 1),
                "content_px": round(page_box.content_w, 1),
                "remainder_px": round(page_box.content_w - page_box.text_w, 1),
                "why": (
                    "the body does not fill the content box and nothing is designed for the rest"
                ),
            },
        )
        for page in pages
        if page_box.content_w - page_box.text_w > 1 and page.role != "close"
    ]
    return Contract(
        material_sha256=material_sha256(material),
        lead=Lead(
            item=str(envelope["id"]),
            title=str(envelope.get("title") or ""),
            # The sequence's answer, when it supplied one; the heuristic's otherwise. The code says
            # which, so an archived edition states who decided the lead rather than leaving it to be
            # inferred from the contract's age (Q103 §1).
            reason=Reason(
                "source" if opened is not None else "lead",
                "sequence"
                if opened is not None
                else "lead.most-paragraphs",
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
        pages=tuple(pages),
        devices=devices,
        structure=structure,
        held=held,
        constraints=CONSTRAINTS,
        source=material,
        box=page_box,
        heights={
            index: item.height
            for index, item in enumerate(page_items(body, page_box, heights, shapes_for_item))
        },
        findings=(*page_findings, *mixed, *repeated_opener, *repeated_deck, *closing, *unbalanced),
        segmentation=found,
        exclusions=exclusions,
        unresolved=settled(found.gaps, held_blocks_of(exclusions)),
        short_blocks=short_blocks(body),
        identity_uncertain=found.identity_uncertain,
        sequence=sequence,
        schedule=roles,
        accounting=found.accounting(
            index for page in pages for span in page.ranges for index in range(span.start, span.end)
        ),
    )


def _page_role(
    page: Any,
    runs: Sequence[BlockRange],
    sequence: Any,
    proposed: str | None,
    first_printed: int,
    lead_profile: Any,
    body: Sequence[Mapping[str, Any]],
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
    """
    from app.composition.intent.archetypes import (
        CLOSE,
        EARNED,
        FRONT,
        READING,
        page_material,
        revalidate,
    )

    if sequence is None or sequence.voice is None:
        return role_for(page.number), None, None
    if proposed is None:
        # The sequence did not plan a page that opens this material: page one is the front and the
        # rest read, exactly as the fallback names them. Recorded as no proposal rather than as a
        # role chosen silently (`role_for`'s own rule for a page past the schedule's end).
        return role_for(page.number), None, None
    material = page_material(
        lead_profile, body, tuple((run.start, run.end) for run in runs)
    )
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


def check_contract(contract: Contract, material: Mapping[str, Any]) -> list[Finding]:
    """Every way the pages stop mapping to the source. Empty means traceable."""
    findings: list[Finding] = []
    items = {str(envelope["id"]): envelope for envelope in material.get("items") or ()}
    envelope = items.get(contract.lead.item)
    if envelope is None:
        return [Finding("range.item-not-in-source", {"item": contract.lead.item})]

    body = _body(envelope)
    printed: list[int] = []
    source_pictures = _pictures(body)
    picture_count = 0

    for page in contract.pages:
        for span in page.ranges:
            if not (0 <= span.start < span.end <= len(body)):
                findings.append(
                    Finding("range.out-of-source", {"page": page.number, **span.as_dict()})
                )
                continue
            printed.extend(range(span.start, span.end))
            picture_count += sum(
                1
                for block in body[span.start : span.end]
                if block.get("kind") == "image" and block.get("url")
            )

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
                        {"page": page.number, "range": passage.range.as_dict()},
                    )
                )
            for text in passage.texts:
                if text not in expected and text:
                    findings.append(
                        Finding(
                            "range.text-not-in-source", {"page": page.number, "text": text[:60]}
                        )
                    )

        for url in page.pictures:
            if url not in source_pictures:
                findings.append(
                    Finding("range.picture-not-in-source", {"page": page.number, "url": url})
                )

    duplicates = sorted(
        {
            index
            for index in printed
            if printed.count(index) > 1 and index not in continued_blocks(contract)
        }
    )
    if duplicates:
        findings.append(Finding("body.duplicated", {"blocks": duplicates}))
    # A block is printed or it is excluded with a reason. Anything else is a silent drop,
    # and a silent drop is the failure this check exists to catch.
    excluded = {index for row in contract.exclusions for index in range(row.start, row.end)}
    both = sorted(set(printed) & excluded)
    if both:
        findings.append(Finding("body.excluded-and-printed", {"blocks": both}))
    missing = sorted(set(range(len(body))) - set(printed) - excluded)
    if missing:
        findings.append(Finding("body.omitted", {"blocks": missing}))
    printed_pictures = sum(
        1
        for index, block in enumerate(body)
        if block.get("kind") == "image" and block.get("url") and index not in excluded
    )
    if picture_count != printed_pictures:
        findings.append(
            Finding(
                "range.picture-count",
                {"printed": picture_count, "in_source": printed_pictures},
            )
        )
    return findings
