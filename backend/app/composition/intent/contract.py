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

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Final

from app.composition.intent.folding import earn_pages, page_role, stated_pages
from app.composition.intent.geometry import PageBox, box
from app.composition.intent.material_digest import material_sha256
from app.composition.intent.pagination import (
    Item,
    estimate_height,
    paginate,
    relocated,
    split_at_boundaries,
)
from app.composition.intent.segments import (
    Exclusion,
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
    from app.composition.intent.profile import MaterialProfile

# A page needs enough text to hold a measure. Below this, the honest outcome is one
# page and a stated refusal; two thin pages are a layout with a hole in it.
MIN_PAGE_BLOCKS: Final[int] = 8

# A figure is a number the item states. This reads a token, not a meaning: the
# clause travels with it so a reader (and a review) can check the number's context.
# One digit alone is usually an ordinal or a list number ("1 —", "Paragraph 0"),
# so a figure must have substance: two digits, or a unit.
NUMBER: Final[re.Pattern[str]] = re.compile(
    r"(?<![\w.])(?:\d[\d.,]*\s?(?:%|percent|million|billion|bn|k)?|\d{2,})(?![\w])"
)

# Splitting on these is the whole of the "understanding": a full stop inside a
# sentence is not read, and the contract does not claim otherwise.
SENTENCE_END: Final[re.Pattern[str]] = re.compile(r"(?<=[.!?])\s+")


class ContractError(ValueError):
    """The material cannot be composed into this contract, and saying so is better."""


@dataclass(frozen=True)
class BlockRange:
    """Half-open block indices into one item's body."""

    start: int
    end: int

    def as_dict(self) -> dict[str, int]:
        return {"start": self.start, "end": self.end}


@dataclass(frozen=True)
class Lead:
    """The item that opens the paper, and where that choice came from."""

    item: str
    title: str
    reason: Reason

    def as_dict(self) -> dict[str, Any]:
        return {"item": self.item, "title": self.title, "reason": self.reason.as_dict()}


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
            "used_px": round(self.used_px, 1),
            "overflow_px": round(self.overflow_px, 1),
            "fits": self.fits,
            "shrunk": [list(row) for row in self.shrunk],
            "segment": None if self.segment is None else self.segment.as_dict(),
            "identity_block": self.identity_block,
            "identity": [row.as_dict() for row in self.identity],
        }


@dataclass(frozen=True)
class Sentence:
    """A sentence the item states, verbatim, and the block it came from."""

    text: str
    range: BlockRange

    def as_dict(self) -> dict[str, Any]:
        return {"text": self.text, "range": self.range.as_dict()}


@dataclass(frozen=True)
class Figure:
    """A number the item states, verbatim, with the clause that states it."""

    value: str
    clause: str
    range: BlockRange

    def as_dict(self) -> dict[str, Any]:
        return {"value": self.value, "clause": self.clause, "range": self.range.as_dict()}


@dataclass(frozen=True)
class Device:
    """A typographic device, its verdict, and the thing it would print.

    `repeats` says the payload is text the source already prints in the reading flow
    (a sentence lifted out of a paragraph we still print in full). Emphasis may
    repeat; it may not replace the paragraph it came from. A device that would give
    the reader less text than the source states is not a device, it is a loss.
    """

    used: bool
    reason: Reason
    payload: Sentence | Figure | None = None
    repeats: bool = False
    # What it costs the page it prints on: measured on the rendered page when the previous
    # pass could see one, estimated from its own type step when it could not.
    height_px: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "used": self.used,
            "repeats": self.repeats,
            "reason": self.reason.as_dict(),
            "payload": None if self.payload is None else self.payload.as_dict(),
            "height_px": round(self.height_px, 1),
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
    accounting: Mapping[str, Mapping[str, int]] = field(default_factory=dict)
    #: Short blocks and what the classifier made of them (`segments.short_block_kind`). An
    #: observation: nothing refuses on it and nothing changes on the page.
    short_blocks: tuple[ShortBlock, ...] = ()
    #: Repeats that printed because identity could not prove sameness (Q34): the opposite
    #: observation to `exclusions`, since the reader gets this picture.
    identity_uncertain: tuple[Reason, ...] = ()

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


#: A deck can be a sentence the body already prints. `image-heavy`'s deck is a promo run that
#: also sits as the front page's first paragraph, so the same words printed twice on one page:
#: once as the story's subtitle and once as a credit line. It is a credit line, not a deck; the
#: note prints and the deck does not, which is the collapse `deck.repeated-in-note` records.
DECK_KINDS: Final[tuple[str, ...]] = ("paragraph", "heading")


def prints_the_deck(deck: str, kind: Any, text: Any) -> bool:
    """Does this body row print the deck's sentence, word for word?"""
    if str(kind or "") not in DECK_KINDS:
        return False
    wanted = " ".join(str(deck or "").split()).casefold()
    printed = " ".join(str(text or "").split()).casefold()
    return bool(wanted) and printed == wanted


def _pictures(body: Sequence[Mapping[str, Any]]) -> list[str]:
    return [
        str(block["url"]) for block in body if block.get("kind") == "image" and block.get("url")
    ]


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in SENTENCE_END.split(text) if part.strip()]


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


def _has_substance(token: str) -> bool:
    """A one-digit number with no unit is a label, not a quantity."""
    digits = sum(character.isdigit() for character in token)
    return digits >= 2 or any(
        word in token.lower() for word in ("%", "percent", "k", "m", "bn", "million", "billion")
    )


YEAR: Final[re.Pattern[str]] = re.compile(r"^(?:19|20)\d{2}$")

# A figure is a salience claim, not a number detector. It is printed only when the
# number's context justifies it, and otherwise withheld with a reason. The engine does
# not know what matters; it knows when it cannot say, and then it does not print 58px.
FIGURE_CONTEXT_WORDS: Final[tuple[str, ...]] = (
    "%",
    "percent",
    "million",
    "billion",
    "billion",
    "people",
    "person",
    "boats",
    "minutes",
    "hours",
    "days",
    "years",
    "states",
    "dollars",
    "pounds",
    "kilometres",
    "kilometers",
    "miles",
    "tonnes",
    "tons",
)


NOUN_WORDS: Final[tuple[str, ...]] = FIGURE_CONTEXT_WORDS


def _meaning(sentence: str, match: re.Match[str]) -> tuple[str, str]:
    """The number plus the noun that gives it meaning, or a reason it has none."""
    value = match.group(0).strip()
    if any(word in value.lower() for word in ("%", "percent", "million", "billion", "bn")):
        return value, "unit-with-clause"
    rest = sentence[match.end() :].strip()
    for word in rest.split()[:2]:
        cleaned = re.sub(r"[^a-z]", "", word.lower())
        if cleaned in NOUN_WORDS:
            return f"{value} {word.strip('.,;:')}", "noun-with-clause"
    if any(word in sentence.lower() for word in NOUN_WORDS):
        # the noun is elsewhere in the clause: keep the bare value, and say how it earns it
        return value, "clause-with-noun"
    return value, "no-meaning"


def _justify(sentence: str, match: re.Match[str]) -> tuple[bool, str]:
    """Can this number be shown big, with this clause, without overclaiming?"""
    before = sentence[: match.start()]
    if before.count("(") > before.count(")"):
        return False, "parenthetical"
    token = match.group(0).strip()
    has_context = any(word in sentence.lower() for word in FIGURE_CONTEXT_WORDS) or "$" in sentence
    if YEAR.match(token) and not has_context:
        return False, "year-alone"
    if not has_context:
        return False, "no-context"
    if len(sentence.split()) < 6:
        return False, "no-context"
    return True, "quantity-with-clause"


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


def _figure(body: Sequence[Mapping[str, Any]], ranges: Sequence[BlockRange]) -> Device:
    """The first number the shown blocks state, if its context justifies it.

    Every number considered and refused is recorded in `params.skipped`, so the choice
    is auditable: a year in a parenthetical is visible as rejected, not invisible.
    """
    withheld: tuple[int, str, str] | None = None
    skipped: list[dict[str, Any]] = []
    for span in ranges:
        for index in range(span.start, span.end):
            block = body[index]
            if block.get("kind") != "paragraph" or not block.get("text"):
                continue
            for sentence in _sentences(str(block["text"])):
                # Every number in the sentence is considered: a year can come first and
                # the quantity that earns the space can follow it.
                for match in NUMBER.finditer(sentence):
                    if not _has_substance(match.group(0)):
                        continue
                    justified, why = _justify(sentence, match)
                    value, salience = _meaning(sentence, match)
                    if justified and salience == "no-meaning":
                        justified, why = False, "no-meaning"
                    if justified:
                        return Device(
                            used=True,
                            reason=Reason(
                                "device",
                                "figure.number-with-context",
                                {
                                    "block": index,
                                    "value": value,
                                    "why": why,
                                    "salience": salience,
                                    "skipped": skipped,
                                },
                            ),
                            payload=Figure(value, sentence, BlockRange(index, index + 1)),
                            repeats=True,
                        )
                    skipped.append({"block": index, "value": value, "why": why})
                    if withheld is None:
                        withheld = (index, value, why)
    if withheld is not None:
        index, value, why = withheld
        return Device(
            used=False,
            reason=Reason(
                "device", "figure.withheld", {"block": index, "value": value, "why": why}
            ),
        )
    return Device(used=False, reason=Reason("device", "figure.no-number-in-source", {}))


def _quote_device(
    profile: MaterialProfile,
    *,
    item: str,
    body: Sequence[Mapping[str, Any]],
    spans: Sequence[BlockRange],
    claimed: set[int],
) -> Device:
    """The pull quote the lead item's profile chose, justified — this file searches nothing.

    `intent/quotation.py` is the one author of which sentence may be pulled: the window, the
    never-rules and the preference order live there and arrive here already applied, so a
    150-character sentence cannot be selected by one module and refused by the other
    (`harness-local/answers.md`, Q81, Q85). The quotation comes from the same material the page
    is built from, so the ownership check below is an assertion rather than a branch: when it
    fires, the profile was handed a different item, and `quote-not-in-item` names both sides.
    """
    quotation = profile.quotation
    if quotation is None:
        refusal = next(
            (row for row in profile.withheld if row.code == "no-quotable-sentence"), None
        )
        return Device(
            used=False,
            reason=Reason(
                "device", "no-quotable-sentence", dict(refusal.params) if refusal else {}
            ),
        )
    printed = {index for span in spans for index in range(span.start, span.end)}
    inside = 0 <= quotation.block < len(body) and quotation.text in str(
        body[quotation.block].get("text") or ""
    )
    if not inside or quotation.block not in printed:
        return Device(
            used=False,
            reason=Reason(
                "device",
                "quote-not-in-item",
                {
                    "item": item,
                    "block": quotation.block,
                    "chars": len(quotation.text),
                    "printed": inside,
                },
            ),
        )
    if quotation.block in claimed:
        # A block prints one device: the number panel has already claimed this paragraph, and two
        # repeats of one paragraph on one page is a duplication, not emphasis.
        return Device(
            used=False,
            reason=Reason("device", "quote.block-claimed", {"block": quotation.block}),
        )
    return Device(
        used=True,
        reason=Reason(
            "device",
            "quote.verbatim-sentence",
            {"block": quotation.block, "chars": len(quotation.text)},
        ),
        payload=Sentence(quotation.text, BlockRange(quotation.block, quotation.block + 1)),
        repeats=True,
    )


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
) -> Contract:
    """Read the frozen material, then paginate it by capacity for one page format.

    `heights` carries measured block heights (the probe's numbers); without it the paginator's
    estimate stands and the caller re-measures: measure → place → re-measure. `rendered_pages` is
    the whole-page re-measure, keyed by `folding.candidate_key`; the fold pass decides a merge on
    it, and this file only hands it on.
    """
    items = list(material.get("items") or ())
    if not items:
        raise ContractError("no items in the material: nothing to compose")

    lead_index = _choose_lead(items)
    envelope = items[lead_index]
    # The profile is a reading of this material, so it is taken here rather than threaded in:
    # one author of "quotable", no caller to forget (`harness-local/answers.md`, Q85). The import
    # is local because `intent/profile.py` imports this module for the figure's salience rule.
    from app.composition.intent.profile import profile_material

    lead_profile = profile_material(material)[str(envelope.get("id"))]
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
    figure = _with_height(_figure(body, spans), "figure", page_box, device_heights)
    claimed = {figure.payload.range.start} if figure.used and figure.payload else set()
    quote = _with_height(
        _quote_device(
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
    fit = paginate(_with_devices(printable, {"figure": figure, "pull_quote": quote}), page_box)
    # A boundary inside a page starts a new page, and the page numbers move with it: the findings
    # are renamed here, so a record written before the split names the page the artifact prints.
    split = split_at_boundaries(
        fit.pages, owner=owner, heights=heights_by_block, box=page_box, findings=fit.findings
    )
    # A boundary does not buy a sheet: fold or hold what cannot fill one, and decide a fold on the
    # height the browser drew for this candidate (`rendered_pages`). The pages are stated as they
    # will print first, keyed by number, because a height is evidence only for the page it measured
    # (Q47 #1): the key binds the material, the fragments, the devices, the role and the furniture.
    stated = stated_pages(
        split,
        body=body,
        starts=frozenset(row.start for row in found.segments),
        box=page_box,
        # The head the plan draws above the body is the lead item's own words (Q61 #3): the plan
        # carries them from this same envelope, and a page that prints them is the one a fold
        # keeps. One source, so the two ends cannot disagree about what the head says.
        head=(
            str(envelope.get("title") or ""),
            str(envelope.get("deck") or ""),
            str(envelope.get("byline") or ""),
        ),
    )
    earned = earn_pages(
        split, owner=owner, box=page_box, rendered_pages=rendered_pages, page_identities=stated
    )
    # A continuation's two pages are the pages its block prints on, resolved against the finished
    # artifact: a boundary split can move one half without the other, and a shifted page number
    # would then name a page the paragraph is not on.
    relocated_findings = relocated(earned.findings, earned.pages)
    fitted = earned.pages
    page_findings = relocated_findings
    # Held pages: the blocks are out of the paper, so they are exclusions with a reason. The
    # accounting stays whole (source = printed + excluded), which is what the ledger checks.
    held_blocks = sorted(
        {
            block
            for finding in page_findings
            if finding.code == "segment.held"
            for block in finding.params.get("blocks", ())
        }
    )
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
    pages: list[Page] = []
    for page in fitted:
        runs = _runs(page.blocks)
        span = BlockRange(page.blocks[0], page.blocks[-1] + 1)
        identity_block = _identity_block(found, page.blocks, body)
        pages.append(
            Page(
                number=page.number,
                role=page_role(page.number),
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
        "figure": _as_placed(figure, placed, "figure"),
        "pull_quote": _as_placed(quote, placed, "pull_quote"),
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
            reason=Reason(
                "structure",
                "continuation.capacity-break"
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
                        "would_need_px": round(page_box.capacity(1), 1),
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
            reason=Reason(
                "lead",
                "lead.most-paragraphs",
                {
                    "order": lead_index,
                    "paragraphs": len(_paragraphs(body)),
                    "of_items": len(items),
                },
            ),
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
        short_blocks=short_blocks(body),
        identity_uncertain=found.identity_uncertain,
        accounting=found.accounting(
            index for page in pages for span in page.ranges for index in range(span.start, span.end)
        ),
    )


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
