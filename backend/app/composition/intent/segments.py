"""Where one payload stops being one story.

A newsletter item is not an article. One payload carries the story, the sponsor block
the publisher sold, a second item's title, and the closing furniture the platform adds
to every send. Printing all of it as one run under the lead's running title says the
promo belongs to the lead. Source fidelity is not editorial identity.

This module answers one question — *which blocks are the same piece of material?* — and
nothing else. It does not decide what prints (the contract does) and it does not decide
where a page breaks (the paginator does). It derives boundaries from the payload's own
structure, and every boundary carries the rule that fired:

| rule | fires on | evidence code |
|---|---|---|
| the first block | index 0 | `boundary.lede-start` |
| a heading | `kind == "heading"` | `boundary.section` |
| a section mark | a numbered paragraph (`1 — …`) | `boundary.section` |
| a sponsor label | `feedparse.is_ad_marker` — the anchored list, reused | `boundary.sponsor` |
| a section mark | a numbered paragraph (`1 — …`, `iv.`) | `boundary.section` |
| closing furniture | the anchored `CLOSING_MARKER` list, or a link line | `boundary.closing` |

Where the rules cannot decide, the module does not invent a seam: a short standalone
paragraph that could open a section or sit inside one is reported as
`boundary.unresolved`, and the block keeps the owner it already had. The page that
carries it says so.

Two vocabularies, two owners, on purpose:

* the sponsor list is `app.plugins.feedparse`'s (`AD_MARKER`, `is_ad_marker`): an ad
  label is an ingestion fact, and a second copy of that list would drift;
* the closing list is `CLOSING_MARKER` here. ADR-0068's prototype list lives in the
  workbench (`scripts/composition_workbench/directions.py`, `CHROME`); a test reads that
  file and fails if the two lists disagree, so there is one vocabulary with a check on
  it, not two copies.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final

from app.composition.intent.terms import Reason, asset_identity
from app.plugins.feedparse import is_ad_marker

KIND_LEDE: Final[str] = "lede"
KIND_SECTION: Final[str] = "section"
KIND_SPONSOR: Final[str] = "sponsor"
KIND_CLOSING: Final[str] = "closing"
KIND_OTHER: Final[str] = "other"

#: Every kind a segment may have. A kind outside this set is a defect, not a category.
KINDS: Final[tuple[str, ...]] = (KIND_LEDE, KIND_SECTION, KIND_SPONSOR, KIND_CLOSING, KIND_OTHER)

#: The block kinds that carry a reader's words. A page is named for the piece its first
#: **substantive** block belongs to: a divider, a rule, a plate or a credit at the top of a page
#: does not name it. `long-read` A4 page 7 was called "The states come for OpenAI" because its
#: first block was the cube divider that ends that story, and the story that opens on that page
#: then printed its own title a second time under an already-correct running head.
SUBSTANTIVE_KINDS: Final[frozenset[str]] = frozenset({"paragraph", "heading", "quote", "list"})


def is_substantive(block: Mapping[str, Any]) -> bool:
    """Does this block carry a reader's words? A picture, a rule or a credit does not."""
    return str(block.get("kind") or "") in SUBSTANTIVE_KINDS


#: A short source block: at most this many characters. The owner's Q18 set the line at "fewer
#: than 12", which is this number; Q21 kept it and split the verdict three ways.
SHORT_BLOCK_MAX_CHARS: Final[int] = 12

#: What ends a sentence. A short block that ends with one of these and is not a numeral is a
#: sentence, however short: `Go.` is a sentence.
SENTENCE_END: Final[str] = ".!?…"

#: A numeral standing alone as a mark: `I.`, `II.`, `IV.`. The source writes a section break as
#: a paragraph of its own, so text shape alone cannot tell it from a one-letter sentence; this is
#: exactly the case Q18's rule missed, because `I.` ends in a period.
MARK_NUMERAL: Final[re.Pattern[str]] = re.compile(r"^[IVXLCDM]{1,7}\.$")

#: The verdicts. `uncertain` is a verdict, not a failure: a short block the rules cannot place is
#: reported as such rather than guessed into one of the others.
SHORT_BLOCK_KINDS: Final[tuple[str, ...]] = ("marker", "sentence", "fragment", "uncertain")


@dataclass(frozen=True)
class ShortBlock:
    """One short source block, and what the classifier made of it. An observation, not a rule.

    Nothing refuses on this row and nothing changes on the page: it exists so a count of `I.`-like
    blocks is visible, and so a presentation decision can be taken later on evidence.
    """

    block: int
    kind: str
    text: str
    source_element: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "block": self.block,
            "kind": self.kind,
            "text": self.text,
            "source_element": self.source_element,
        }


def short_blocks(body: Sequence[Mapping[str, Any]]) -> tuple[ShortBlock, ...]:
    """Every short block in a body, with its verdict and the source element it came from."""
    found: list[ShortBlock] = []
    for index, block in enumerate(body):
        source_element = str(block.get("kind") or "unknown")
        verdict = short_block_kind(source_element, block.get("text"))
        if verdict is None:
            continue
        found.append(
            ShortBlock(
                block=index,
                kind=verdict,
                text=str(block.get("text") or "").strip(),
                source_element=source_element,
            )
        )
    return tuple(found)


def short_block_kind(kind: str, text: str | None) -> str | None:
    """What a short source block is: `marker`, `sentence`, `fragment`, `uncertain` — or None.

    An **observation**, not a rule about what prints: `long-read` block 3 is the text `I.`, and a
    reader meets a stray numeral between the disclosure and the drop-cap opening. Q18 decided to
    keep printing it and name the class. Q21 amended the name: the old rule (`<12 chars` and no
    sentence-ending punctuation) did not catch `I.`, because `I.` ends in a period.

    **Source element evidence wins over text shape**: a heading is a marker whatever its
    characters are. Nothing here changes what prints, and nothing is refused.
    """
    body = (text or "").strip()
    if not body or len(body) >= SHORT_BLOCK_MAX_CHARS:
        return None
    if kind == "heading":
        # Source element evidence wins over text shape: a short heading is a mark, whatever
        # punctuation it carries, and a story title is never a fragment of one.
        return "marker"
    if kind != "paragraph":
        # A short list row, quote or unknown kind: the rules say nothing about it, and saying so
        # is the answer. `is_substantive` settles whether it counts as words; this does not.
        return "uncertain"
    if MARK_NUMERAL.fullmatch(body):
        return "marker"
    if body[-1] in SENTENCE_END:
        return "sentence"
    return "fragment"

#: A piece of material that has no title of its own prints under a label, not the lead's
#: title. A label names the material ("closing matter"), the way `ledger.REPEAT_LABEL` names
#: a repeat; it never claims to be the source's words. One home, because the page head, the
#: section opener and the ledger's identity check must name the same material the same way.
LABELS: Final[dict[str, str]] = {
    KIND_CLOSING: "closing matter",
    KIND_OTHER: "another item",
    KIND_SPONSOR: "sponsor copy",
}


def own_title(segment: Segment | None) -> str:
    """The name a piece of material prints under: its own title, or the label of its kind."""
    if segment is None:
        return ""
    return str(segment.title or LABELS.get(str(segment.kind), ""))


#: The rule codes this module emits. A code not declared here is a test failure, so a
#: boundary cannot become prose by growing a string nobody reviewed.
BOUNDARY_CODES: Final[tuple[str, ...]] = (
    "boundary.lede-start",
    "boundary.section",
    "boundary.sponsor",
    "boundary.item-title",
    "boundary.closing",
    "boundary.closing-link-line",
    "boundary.sponsor-end",
    "boundary.unresolved",
    "boundary.divider",
)

#: Exclusion codes this module can emit. A divider is furniture, not content; a duplicate
#: figure is a repeat that fails the shape or position test, so it is not a seam either.
EXCLUSION_CODES: Final[tuple[str, ...]] = (
    "exclude.sponsor-copy",
    "excluded.divider",
    "excluded.duplicate-figure",
)

#: The divider rule's constants, stated once.
DIVIDER_MIN_OCCURRENCES: Final[int] = 2
DIVIDER_MIN_ASPECT: Final[float] = 6.0
DIVIDER_MAX_HEIGHT_SHARE: Final[float] = 0.04

#: A sponsor unit at the head of an item is a pair in the wild: a label ("Presented by …")
#: and/or a banner image, before the lede. The label words come from `feedparse`; the banner
#: is a strip, so the shape test is the same one dividers use.
SPONSOR_TEXT: Final[re.Pattern[str]] = re.compile(
    r"(?ix)(sponsor|presented\s+by|brought\s+to\s+you\s+by|advertis|paid\s+(?:post|partner|content)|promo\s+code|partner\s+content|chargebee)"
)
SPONSOR_BANNER_MIN_ASPECT: Final[float] = 6.0

#: A payload that is mostly pictures is a photo set or an illustrated post. Repeated pictures
#: there are the content, and a divider rule would delete the author's material. Above this
#: share of standalone pictures the rule does not fire at all.
GALLERY_IMAGE_SHARE: Final[float] = 0.34
GALLERY_MIN_IMAGES: Final[int] = 5

#: Material that is not the writer's text and does not print in this slice. Paid
#: placement is the one exclusion the owner default allows; everything else prints,
#: under a title of its own.
EXCLUDED_KINDS: Final[frozenset[str]] = frozenset({KIND_SPONSOR})

#: Closing furniture: the platform's own prompt, not the story. The pattern is anchored
#: and the text must be short (`CLOSING_MAX_CHARS`), so a sentence that merely mentions
#: subscribing is not a boundary. The phrases follow ADR-0068 and the workbench list.
CLOSING_MARKER: Final[re.Pattern[str]] = re.compile(
    r"""(?ix)
    ^\s*(?:
        (?:like\s*(?:&|and)\s*)?subscribe\b
      | subscribe\s+(?:now|to|for|here)
      | share(?:\s+(?:this|the)\s+(?:post|article|piece|issue))?
      | leave\s+a\s+comment
      | comment(?:\s+below)?
      | support\s+us
      | read\s+more
      | sign\s+up
      | follow\s+us
      | give\s+a\s+gift(?:\s+subscription)?
      | gift(?:\s+a)?\s+subscription
      | (?:send\s+us\s+a\s+)?tip(?:\s+us)?
      | talk\s+to\s+us
      | unsubscribe
      | manage\s+(?:your\s+)?subscription
      | upgrade\s+(?:your\s+)?(?:subscription|plan)
      | check\s+out\b
      | become\s+a\s+(?:paid|founding)\s+subscriber
    )\b
    """
)

#: A prompt is a label, not prose. Longer than this and it is a sentence about the
#: platform, which prints where the writer put it. ADR-0068 uses the same reasoning.
CLOSING_MAX_CHARS: Final[int] = 80

#: How many blocks one paid run may take in composition. Bigger than the ingestion
#: budget (`AD_SKIP_BUDGET`) because a real paid block is a label, a title, pictures and a
#: link line; a run that reaches this cap is reported as an unresolved boundary.
SPONSOR_RUN_MAX: Final[int] = 10

#: A link line: two or more short link names the platform prints as one block
#: ("YouTube | Apple | Spotify | RSS"). It is furniture, not a sentence, so it is a
#: closing boundary wherever it appears.
LINK_LINE: Final[re.Pattern[str]] = re.compile(r"^[^|·]{1,30}(?:\s*[|·]\s*[^|·]{1,30}){1,}$")

#: A section mark: `1 — Sacred margins`, `iv. A note`, `2) Next`. The number is the
#: source's own numbering; this module never adds one.
SECTION_MARK: Final[re.Pattern[str]] = re.compile(r"^\s*(?:\d{1,2}|[ivx]{1,4})\s*[.)—\u2013-]\s+\S")

#: A paragraph that looks like a title but carries no mark: short, no terminal stop.
#: It could open a section or sit inside one, and this module cannot tell which.
TITLE_MAX_WORDS: Final[int] = 12


@dataclass(frozen=True)
class Segment:
    """One run of blocks that belongs to one piece of material."""

    kind: str
    start: int
    end: int
    title: str | None
    evidence: Reason

    @property
    def blocks(self) -> tuple[int, ...]:
        return tuple(range(self.start, self.end))

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "start": self.start,
            "end": self.end,
            "title": self.title,
            "blocks": self.end - self.start,
            "evidence": self.evidence.as_dict(),
        }


@dataclass(frozen=True)
class Gap:
    """A boundary the rules cannot establish. The owner is kept; the seam is named."""

    at: int
    reason: Reason

    def as_dict(self) -> dict[str, Any]:
        return {"at": self.at, "reason": self.reason.as_dict()}


@dataclass(frozen=True)
class Exclusion:
    """A segment this slice does not print, with the reasons in order."""

    kind: str
    start: int
    end: int
    reason: Reason
    evidence: Reason

    @property
    def evidence_codes(self) -> tuple[str, ...]:
        return (self.evidence.code, self.reason.code)

    @property
    def blocks(self) -> tuple[int, ...]:
        return tuple(range(self.start, self.end))

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "start": self.start,
            "end": self.end,
            "blocks": self.end - self.start,
            "codes": list(self.evidence_codes),
            "reason": self.reason.as_dict(),
            "evidence": self.evidence.as_dict(),
        }


@dataclass(frozen=True)
class Segmentation:
    """The whole payload, partitioned, plus the seams the rules could not decide."""

    segments: tuple[Segment, ...]
    gaps: tuple[Gap, ...] = field(default_factory=tuple)
    repeats: tuple[Exclusion, ...] = field(default_factory=tuple)

    def title_at(self, block: int) -> str | None:
        return self.owner(block).title

    def owner(self, block: int) -> Segment:
        for row in self.segments:
            if row.start <= block < row.end:
                return row
        raise ValueError(f"block {block} is outside every segment: the partition has a hole")

    def excluded(self) -> tuple[Exclusion, ...]:
        """Every exclusion, one row per block, strongest claim first.

        A block can meet two rules at once — a banner at the head of the item that also repeats
        later is both a sponsor unit and a duplicate figure. One exclusion, with the strongest
        evidence, is the honest record; two rows for one block double-count it.
        """
        # Strongest claim first. A specific unit's evidence (an inline sponsor banner) outranks
        # the general run rule, which would otherwise claim the same block as "sponsor copy".
        priority = {
            "excluded.sponsor": 0,
            "exclude.sponsor-copy": 1,
            "excluded.divider": 2,
            "excluded.duplicate-figure": 3,
            "segment.held": 4,
        }
        covered = {index for row in self.repeats for index in row.blocks}
        rows = (
            tuple(
                Exclusion(
                    kind=row.kind,
                    start=row.start,
                    end=row.end,
                    reason=Reason(
                        "exclusion",
                        "exclude.sponsor-copy",
                        {
                            "blocks": row.end - row.start,
                            "marker": row.evidence.params.get("marker"),
                            "why": "paid placement, not the item's text",
                        },
                    ),
                    evidence=row.evidence,
                )
                for row in self.segments
                if row.kind in EXCLUDED_KINDS and not set(range(row.start, row.end)) <= covered
            )
            + self.repeats
        )
        kept: list[Exclusion] = []
        claimed: set[int] = set()
        for row in sorted(rows, key=lambda r: priority.get(r.reason.code, 9)):
            fresh = [index for index in row.blocks if index not in claimed]
            if not fresh:
                continue
            kept.append(
                replacement_block(row, fresh[0], fresh[-1] + 1)
                if len(fresh) < len(row.blocks)
                else row
            )
            claimed.update(fresh)
        return tuple(sorted(kept, key=lambda row: row.start))

    def accounting(self, printed: Iterable[int]) -> dict[str, dict[str, int]]:
        """Per kind: source, printed, excluded. Printed + excluded = source, by check."""
        drawn = set(printed)
        rows: dict[str, dict[str, int]] = {
            kind: {"source": 0, "printed": 0, "excluded": 0} for kind in KINDS
        }
        for row in self.segments:
            count = row.end - row.start
            rows[row.kind]["source"] += count
            if row.kind in EXCLUDED_KINDS:
                rows[row.kind]["excluded"] += count
            else:
                rows[row.kind]["printed"] += sum(1 for index in row.blocks if index in drawn)
        return rows

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": 1,
            "segments": [row.as_dict() for row in self.segments],
            "gaps": [gap.as_dict() for gap in self.gaps],
            "exclusions": [row.as_dict() for row in self.excluded()],
        }


def _normalise(text: str) -> str:
    return " ".join(text.strip().lower().split()).rstrip(".!…")


def _text(block: Mapping[str, Any]) -> str:
    return str(block.get("text") or "")


def _title_like(block: Mapping[str, Any]) -> bool:
    """A short standalone paragraph: it could open a section, and it could not."""
    if block.get("kind") != "paragraph":
        return False
    text = _text(block).strip()
    if not text or text[-1] in ".!?":
        return False
    words = text.split()
    return 2 <= len(words) <= TITLE_MAX_WORDS


def _closing(block: Mapping[str, Any]) -> str | None:
    """The closing rule that fires on this block, or None. A heading can be closing matter.

    "Talk to us" is a heading in the payload and an invitation to the reader, not a
    section of the story: the anchored list runs before the heading rule for that reason.
    """
    text = _text(block).strip()
    if not text or len(text) > CLOSING_MAX_CHARS:
        return None
    if CLOSING_MARKER.search(text):
        return "boundary.closing"
    if LINK_LINE.match(text):
        return "boundary.closing-link-line"
    return None


def _section_title(block: Mapping[str, Any]) -> str | None:
    """The title a section carries, if this block opens one."""
    text = _text(block).strip()
    if not text:
        return None
    if block.get("kind") == "heading":
        return text
    if block.get("kind") == "paragraph" and SECTION_MARK.search(text):
        return text
    return None


def _block_at(body: Sequence[Mapping[str, Any]], index: int) -> Mapping[str, Any]:
    return body[index]


def _sponsor_run(body: Sequence[Mapping[str, Any]], marker: int) -> tuple[int, bool]:
    """Where a marker-anchored paid run ends, and whether the cap cut it short.

    The marker announces that what follows is paid. The run has three parts:

    1. the sponsor's own heading, if one follows immediately — "A message from our
       sponsor" then "Infrastructure for scaling AI monetization" is the canonical paid
       shape, and that heading names the sponsor, so it is not a section of the story;
    2. the copy that follows it;
    3. the next heading, which is where the article resumes.

    The ingestion rule drops a marker and four blocks; that budget is too small for a
    composition run (a real paid block is a label, a title, two pictures, a paragraph and
    a link line). `SPONSOR_RUN_MAX` is this module's cap, and a run that reaches the cap
    says so: where the paid copy ends is then not established, and the caller records an
    unresolved boundary rather than an invented seam.
    """
    end = marker + 1
    copied = False
    while end < len(body) and (end - marker) <= SPONSOR_RUN_MAX:
        block = body[end]
        if block.get("kind") == "heading":
            if copied:
                return end, False
            end += 1  # the sponsor's own heading
            continue
        copied = True
        end += 1
    return end, (end - marker) > SPONSOR_RUN_MAX


@dataclass(frozen=True)
class _Mark:
    """A boundary being discovered. `end is None` means it runs until the next mark."""

    kind: str
    start: int
    end: int | None
    title: str | None
    evidence: Reason


def replacement_block(row: Exclusion, start: int, end: int) -> Exclusion:
    """The same claim over the blocks that no stronger claim already covers."""
    return Exclusion(kind=row.kind, start=start, end=end, reason=row.reason, evidence=row.evidence)


def _standalone_image(block: Mapping[str, Any]) -> bool:
    """An image block with no text in it: the only kind that can be furniture."""
    return (
        block.get("kind") == "image"
        and bool(block.get("url"))
        and not str(block.get("text") or "").strip()
    )


def _in_text_run(body: Sequence[Mapping[str, Any]], index: int) -> bool:
    """True when a text block sits on both sides: a divider lives between runs, not at an edge."""
    before = any(
        _text(_block_at(body, other)).strip()
        for other in range(index - 1, -1, -1)
        if _block_at(body, other).get("kind") in ("paragraph", "heading")
    )
    after = any(
        _text(_block_at(body, other)).strip()
        for other in range(index + 1, len(body))
        if _block_at(body, other).get("kind") in ("paragraph", "heading")
    )
    return before and after


def _divider_shape(
    shape: tuple[int, int] | None, page_h: float, content_w: float
) -> tuple[bool, str, dict[str, Any]]:
    """The shape test: a wide rule, or something that renders as a hairline on the page."""
    if shape is None:
        return False, "shape-unmeasured", {}
    width, height = shape
    if width <= 0 or height <= 0:
        return False, "shape-invalid", {"shape": list(shape)}
    aspect = width / height
    rendered = content_w * height / width
    share = rendered / page_h if page_h else 1.0
    evidence = {
        "aspect": round(aspect, 2),
        "rendered_px": round(rendered, 1),
        "height_share": round(share, 4),
        "content_w": round(content_w, 1),
        "page_h": round(page_h, 1),
    }
    if aspect >= DIVIDER_MIN_ASPECT or share <= DIVIDER_MAX_HEIGHT_SHARE:
        return True, "divider-shape", evidence
    return False, "shape", evidence


def _sponsor_label(block: Mapping[str, Any]) -> str | None:
    """The words that make a block a sponsor label, or None."""
    text = f"{_text(block)} {block.get('alt') or ''}".strip()
    match = SPONSOR_TEXT.search(text)
    return text[:80] if match else None


def find_inline_sponsor(
    body: Sequence[Mapping[str, Any]],
    *,
    image_shapes: Mapping[int, tuple[int, int]] | None = None,
    page_h: float = 0.0,
    content_w: float = 0.0,
) -> tuple[Exclusion, ...]:
    """A sponsor unit at the head of the item, before the lede.

    The labelled case (a text block matching `feedparse`'s ad markers) is handled by the
    main loop. This is the other shape the gate found: one or more banner images before the
    first text block, with no heading to announce them. A unit is a banner when the shape is
    a strip (aspect >= 6:1) and the alt or identity says sponsor, **or** it is the first
    block and the shape is a banner strip and the alt carries the label.

    A plain photo at the head is not a sponsor: a photo has ordinary proportions or no
    sponsor words, and this function returns nothing for it.
    """
    shapes = image_shapes or {}
    rows: list[Exclusion] = []
    index = 0
    while index < len(body) and _standalone_image(_block_at(body, index)):
        block = _block_at(body, index)
        shape = shapes.get(index)
        label = _sponsor_label(block)
        wide = (
            shape is not None and shape[1] > 0 and shape[0] / shape[1] >= SPONSOR_BANNER_MIN_ASPECT
        )
        if shape is None:
            index += 1
            continue  # no shape evidence: print it and claim nothing
        if not (wide and (label or index == 0)):
            break
        height_share = (
            round(content_w * shape[1] / shape[0] / page_h, 4) if page_h and shape[0] else None
        )
        rows.append(
            Exclusion(
                kind="sponsor-unit",
                start=index,
                end=index + 1,
                reason=Reason(
                    "exclusion",
                    "excluded.sponsor",
                    {
                        "block": index,
                        "label": label or "unlabelled banner",
                        "label_source": "alt" if label else "first-block-banner",
                        "why": "head-banner",
                        "shape": {
                            "aspect": round(shape[0] / shape[1], 2) if shape[1] else None,
                            "height_share": height_share,
                        },
                    },
                ),
                evidence=Reason(
                    "boundary",
                    "boundary.sponsor",
                    {"block": index, "label": label or "", "why": "head-banner"},
                ),
            )
        )
        index += 1
    return tuple(rows)


def find_repeats(
    body: Sequence[Mapping[str, Any]],
    *,
    image_shapes: Mapping[int, tuple[int, int]] | None = None,
    page_h: float = 0.0,
    content_w: float = 0.0,
    plate_url: str | None = None,
) -> tuple[tuple[Exclusion, ...], tuple[_Mark, ...]]:
    """Repeated picture identities: the first prints, the repeats are excluded, and only a
    qualifying repeat is allowed to claim a seam.

    The rule, in one place, with each condition stated as evidence:

    1. same `asset_identity` (percent-decode, drop query, last path segment, resize tokens);
    2. two or more standalone occurrences;
    3. each excluded occurrence sits between two runs of text;
    4. the shape supports furniture: aspect >= 6:1, or a rendered height under 4% of the page.

    All four: `excluded.divider` + `boundary.divider`. Anything less: `excluded.duplicate-figure`
    and **no boundary** — a logo that appears twice is not a seam.
    """
    shapes = image_shapes or {}

    # Scope guard: on a feed (Substack and friends) a repeated rule is furniture; on a photo
    # set the same repetition is the article. Deduce nothing where repeated pictures are the
    # content.
    standalone = [index for index in range(len(body)) if _standalone_image(_block_at(body, index))]
    if (
        len(standalone) >= GALLERY_MIN_IMAGES
        and len(standalone) / max(1, len(body)) >= GALLERY_IMAGE_SHARE
    ):
        return (), ()

    groups: dict[str, list[int]] = {}
    for index in range(len(body)):
        block = _block_at(body, index)
        if _standalone_image(block):
            groups.setdefault(asset_identity(str(block["url"])), []).append(index)

    exclusions: list[Exclusion] = []
    marks: list[_Mark] = []
    for identity, blocks in groups.items():
        if len(blocks) < DIVIDER_MIN_OCCURRENCES:
            continue
        # Usually the first occurrence is content and the repeats are furniture. When the lead's
        # own plate carries the identity, the plate *is* the first occurrence: every body copy
        # of it is furniture, and the plate prints once.
        first_is_content = asset_identity(plate_url or "") != identity
        for occurrence, index in enumerate(blocks):
            if occurrence == 0 and first_is_content:
                continue
            between = _in_text_run(body, index)
            measured = index in shapes
            if not measured:
                # No shape evidence: when in doubt, print the picture and claim no boundary.
                continue
            ok_shape, why_shape, shape_evidence = _divider_shape(
                shapes.get(index), page_h, content_w
            )
            if not ok_shape:
                # A repeat that is not furniture-shaped is content both times: two ordinary
                # pictures that happen to be the same asset both print. Only a strip is a
                # candidate at all.
                continue
            divider = between
            reason = Reason(
                "exclusion",
                "excluded.divider" if divider else "excluded.duplicate-figure",
                {
                    "identity": identity,
                    "block": index,
                    "occurrence": occurrence,
                    "count": len(blocks),
                    "occurrences": list(blocks),
                    "between_text_runs": between,
                    "why": why_shape if not divider else "divider-furniture",
                    "shape": shape_evidence,
                },
            )
            evidence = Reason(
                "boundary",
                "boundary.divider" if divider else "boundary.duplicate-figure",
                {"block": index, "occurrence": occurrence, "identity": identity},
            )
            exclusions.append(
                Exclusion(
                    kind="divider" if divider else "duplicate-figure",
                    start=index,
                    end=index + 1,
                    reason=reason,
                    evidence=evidence,
                )
            )
            if divider:
                marks.append(
                    _Mark(
                        KIND_SECTION,
                        index,
                        None,
                        None,
                        Reason(
                            "boundary",
                            "boundary.divider",
                            {
                                "block": index,
                                "occurrence": occurrence,
                                "identity": identity,
                                "count": len(blocks),
                                **shape_evidence,
                            },
                        ),
                    )
                )
    return tuple(exclusions), tuple(marks)


def segment(
    body: Sequence[Mapping[str, Any]],
    *,
    item_title: str = "",
    other_titles: Sequence[tuple[str, str]] = (),
    image_shapes: Mapping[int, tuple[int, int]] | None = None,
    page_h: float = 0.0,
    content_w: float = 0.0,
    plate_url: str | None = None,
) -> Segmentation:
    """Partition one item's body into the pieces of material it actually carries.

    `other_titles` is `(item id, title)` for the other items in the material: a heading
    in this payload that repeats a title the material already carries is that item's
    title, not a section of this one. The material states it; this module does not guess
    it from style.
    """
    by_title = {_normalise(title): (item_id, title) for item_id, title in other_titles if title}
    repeat_exclusions, repeat_marks = find_repeats(
        body,
        image_shapes=image_shapes,
        page_h=page_h,
        content_w=content_w,
        plate_url=plate_url,
    )
    sponsor_rows = find_inline_sponsor(
        body, image_shapes=image_shapes, page_h=page_h, content_w=content_w
    )
    marks: list[_Mark] = list(repeat_marks)
    if sponsor_rows:
        marks.append(
            _Mark(
                KIND_SPONSOR,
                sponsor_rows[0].start,
                sponsor_rows[-1].end,
                None,
                sponsor_rows[0].evidence,
            )
        )
    gaps: list[Gap] = []
    index = 0
    while index < len(body):
        block = _block_at(body, index)
        text = _text(block).strip()

        if is_ad_marker(dict(block)):
            end, at_cap = _sponsor_run(body, index)
            marks.append(
                _Mark(
                    KIND_SPONSOR,
                    index,
                    end,
                    None,
                    Reason(
                        "boundary",
                        "boundary.sponsor",
                        {
                            "marker": index,
                            "label": text[:60],
                            "blocks": end - index,
                            "cap": SPONSOR_RUN_MAX,
                            "at_cap": at_cap,
                        },
                    ),
                )
            )
            if at_cap:
                # The cap stopped the run, not a heading: where the paid copy ends is a
                # boundary the rules cannot establish, and the page must say so.
                gaps.append(
                    Gap(
                        at=end,
                        reason=Reason(
                            "boundary",
                            "boundary.unresolved",
                            {
                                "block": end,
                                "why": "the paid run reached its cap; the article may resume here",
                                "cap": SPONSOR_RUN_MAX,
                            },
                        ),
                    )
                )
            index = end
            continue

        other = by_title.get(_normalise(text)) if text else None
        if other is not None and block.get("kind") in ("heading", "paragraph"):
            marks.append(
                _Mark(
                    KIND_OTHER,
                    index,
                    None,
                    other[1],
                    Reason(
                        "boundary",
                        "boundary.item-title",
                        {"item": other[0], "title": other[1], "block": index},
                    ),
                )
            )
            index += 1
            continue

        closing = _closing(block)
        if closing is not None:
            end = _closing_run(body, index, by_title)
            marks.append(
                _Mark(
                    KIND_CLOSING,
                    index,
                    end,
                    None,
                    Reason(
                        "boundary",
                        closing,
                        {
                            "marker": index,
                            "label": text[:60],
                            "blocks": end - index,
                            "on": str(block.get("kind") or "unknown"),
                        },
                    ),
                )
            )
            index = end
            continue

        title = _section_title(block)
        if title is not None:
            marks.append(
                _Mark(
                    KIND_SECTION,
                    index,
                    None,
                    title,
                    Reason(
                        "boundary",
                        "boundary.section",
                        {
                            "block": index,
                            "on": "heading" if block.get("kind") == "heading" else "section-mark",
                        },
                    ),
                )
            )
            index += 1
            continue

        if _title_like(block):
            gaps.append(
                Gap(
                    at=index,
                    reason=Reason(
                        "boundary",
                        "boundary.unresolved",
                        {
                            "block": index,
                            "why": (
                                "short standalone paragraph: a section title, or a line inside one"
                            ),
                            "words": len(text.split()),
                        },
                    ),
                )
            )
        index += 1

    return Segmentation(
        _assemble(body, marks, item_title),
        tuple(gaps),
        repeat_exclusions + sponsor_rows,
    )


def _closing_run(
    body: Sequence[Mapping[str, Any]], marker: int, by_title: Mapping[str, tuple[str, str]]
) -> int:
    """Closing furniture runs to the next section, the next story, or the end.

    The platform's prompts arrive as a tail: a subscribe line, a share line, then a few
    promo paragraphs with no label of their own. Each block after the marker belongs to
    the same tail until the payload shows structure again.
    """
    end = marker + 1
    while end < len(body):
        block = body[end]
        if is_ad_marker(dict(block)):
            break
        if _section_title(block) is not None:
            break
        text = _text(block).strip()
        if text and _normalise(text) in by_title:
            break
        end += 1
    return end


def _assemble(
    body: Sequence[Mapping[str, Any]], marks: Sequence[_Mark], item_title: str
) -> tuple[Segment, ...]:
    """Every block, once, in source order: marks start segments, nothing is left out.

    A run mark (paid, closing) can stop before the next mark. The blocks between the two
    are the material that was interrupted, and they resume under the owner they had
    before the run — `boundary.sponsor-end` says the ad interrupted a piece, it did not
    end it. A run mark never eats the text that follows it.
    """
    ordered = sorted(marks, key=lambda row: row.start)
    rows: list[Segment] = []
    cursor = 0
    for position, mark in enumerate(ordered):
        next_start = ordered[position + 1].start if position + 1 < len(ordered) else len(body)
        if mark.start > cursor:
            rows.append(_resume(cursor, mark.start, rows, item_title))
        end = next_start if mark.end is None else min(mark.end, next_start)
        rows.append(Segment(mark.kind, mark.start, end, mark.title, mark.evidence))
        cursor = end
    if cursor < len(body):
        rows.append(_resume(cursor, len(body), rows, item_title))
    if not rows:
        return (_lede(0, len(body), item_title),)
    return tuple(rows)


def _resume(
    start: int,
    end: int,
    rows: Sequence[Segment],
    item_title: str,
) -> Segment:
    """The material that continues after a run: its previous owner, named as resumed."""
    previous = next(
        (row for row in reversed(rows) if row.kind != KIND_SPONSOR),
        None,
    )
    if previous is None:
        return _lede(start, end, item_title)
    return Segment(
        previous.kind,
        start,
        end,
        previous.title,
        Reason("boundary", "boundary.sponsor-end", {"at": start, "resumes": previous.kind}),
    )


def _lede(start: int, end: int, item_title: str) -> Segment:
    """The opening run: the item's own text, before any other mark fires."""
    return Segment(
        KIND_LEDE,
        start,
        end,
        item_title or None,
        Reason("boundary", "boundary.lede-start", {"at": start}),
    )
