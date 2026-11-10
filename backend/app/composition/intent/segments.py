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
from collections.abc import Container, Iterable, Mapping, Sequence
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
)

#: Exclusion codes this module can emit. `separator.divider` is the narrow case: an image is a
#: picture unless *its own occurrence* carries divider evidence, and such a divider claims no
#: boundary (ADR-0075, amendment 1). `excluded.sponsor-repeat` is the other: the identity was
#: excluded as sponsor art earlier in the item, so this occurrence does not print either (Q26).
#: The opposite case is observed, not excluded: `picture.repeat-kept`.
EXCLUSION_CODES: Final[tuple[str, ...]] = (
    "exclude.sponsor-copy",
    "excluded.sponsor-repeat",
    "separator.divider",
)

#: A sponsor unit at the head of an item is a pair in the wild: a label ("Presented by …")
#: and/or a banner image, before the lede. The label words come from `feedparse`; a banner is a
#: strip, and that is a measurement of the advertiser's artwork, not of the story.
SPONSOR_TEXT: Final[re.Pattern[str]] = re.compile(
    r"(?ix)(sponsor|presented\s+by|brought\s+to\s+you\s+by|advertis|paid\s+(?:post|partner|content)|promo\s+code|partner\s+content|chargebee)"
)
SPONSOR_BANNER_MIN_ASPECT: Final[float] = 6.0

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
    """A segment this slice does not print, with the reasons in order.

    `evidence` is the boundary the exclusion belongs to, when there is one: a sponsor banner heads
    an item, a paid run interrupts a piece. A divider claims no boundary — the space it leaves
    closes up — so its evidence is None rather than a boundary code for a seam nobody claimed.
    """

    kind: str
    start: int
    end: int
    reason: Reason
    evidence: Reason | None = None

    @property
    def evidence_codes(self) -> tuple[str, ...]:
        if self.evidence is None:
            return (self.reason.code,)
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
            "evidence": self.evidence.as_dict() if self.evidence is not None else None,
        }


@dataclass(frozen=True)
class Segmentation:
    """The whole payload, partitioned, plus the seams the rules could not decide."""

    segments: tuple[Segment, ...]
    gaps: tuple[Gap, ...] = field(default_factory=tuple)
    #: The exclusions found before the segments were assembled: the sponsor unit's rows, the
    #: advertiser's artwork where it appears again, and the publisher's dividers. `excluded()`
    #: merges them with the excluded segment kinds, and `separators` reads back the ones that are
    #: separators, which are not material at all.
    exclusions: tuple[Exclusion, ...] = field(default_factory=tuple)
    #: Repeats that printed because nothing proved them decorative (`picture.repeat-kept`).
    repeats_kept: tuple[Reason, ...] = field(default_factory=tuple)

    @property
    def separators(self) -> tuple[Exclusion, ...]:
        """The images that are dividers, not pictures (Q24)."""
        return tuple(row for row in self.exclusions if row.reason.code == "separator.divider")

    def title_at(self, block: int) -> str | None:
        return self.owner(block).title

    def owner(self, block: int) -> Segment:
        for row in self.segments:
            if row.start <= block < row.end:
                return row
        raise ValueError(f"block {block} is outside every segment: the partition has a hole")

    def excluded(self) -> tuple[Exclusion, ...]:
        """Every exclusion, one row per block, strongest claim first.

        A block can meet two rules at once — a banner at the head of the item that is also
        divider-shaped is both a sponsor unit and the publisher's divider. One exclusion, with the
        strongest evidence, is the honest record; two rows for one block double-count it.
        """
        # Strongest claim first. A specific unit's evidence (an inline sponsor banner, or its
        # artwork met again) outranks the general run rule, which would otherwise claim the same
        # block as "sponsor copy", and outranks the divider rule: the reason a reader does not see
        # the advertiser's strip is that we do not print advertisements, not that it is a rule.
        priority = {
            "excluded.sponsor": 0,
            "excluded.sponsor-repeat": 1,
            "exclude.sponsor-copy": 2,
            "separator.divider": 3,
            "segment.held": 4,
        }
        covered = {index for row in self.exclusions for index in row.blocks}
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
            + self.exclusions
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
        """Per kind: source, printed, excluded. Printed + excluded = source, by check.

        A divider is on **neither** side of that comparison (Q24): it is not content, so it is not
        a source block, it is not printed, and it is not an exclusion that a reader lost. Counting
        it as a dropped picture would turn removing one into "a picture went missing", which is how
        a correct change gets reverted by a test.

        Every other exclusion is a block a reader did not get, on the kind that owned it — which is
        why the sponsor's artwork met again is counted here rather than left off both sides. The
        two sides are read from `excluded()`, so a second notion of "what was dropped" cannot
        arise between the record and the count.
        """
        drawn = set(printed)
        separators = {index for row in self.separators for index in row.blocks}
        dropped = {
            index
            for row in self.excluded()
            if row.reason.code != "separator.divider"
            for index in row.blocks
        }
        rows: dict[str, dict[str, int]] = {
            kind: {"source": 0, "printed": 0, "excluded": 0} for kind in KINDS
        }
        for row in self.segments:
            for index in row.blocks:
                if index in separators:
                    continue
                rows[row.kind]["source"] += 1
                if index in dropped:
                    rows[row.kind]["excluded"] += 1
                elif index in drawn:
                    rows[row.kind]["printed"] += 1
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


def _picture_url(block: Mapping[str, Any]) -> str | None:
    """The url of a block that draws a picture, or None. `contract._pictures` asks the same."""
    if block.get("kind") != "image":
        return None
    url = block.get("url")
    return str(url) if url else None


def _identity_of(block: Mapping[str, Any]) -> str | None:
    """The identity of the picture a block draws, or None: the one question a repeat asks."""
    url = _picture_url(block)
    return asset_identity(url) if url is not None else None


def _standalone_image(block: Mapping[str, Any]) -> bool:
    """An image block with no text in it: the only kind that can be a sponsor banner."""
    return _picture_url(block) is not None and not str(block.get("text") or "").strip()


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


#: A divider is short and wide **as the reader meets it**, not in source pixels. Calibrated on this
#: corpus: every publisher divider here renders 172.1px tall at 657.6 wide (3.82:1), and the nearest
#: picture that must keep printing (`image-heavy` block 28) renders 219.2px (3.0:1). 180px / 3.5:1
#: sits between them, and a photograph at 1.5:1 is nowhere near it. The shape is the weaker of the
#: two signals: it says a block *looks* like a rule, and four wide screenshots in this corpus look
#: like one without being one, so a shape needs a repeat (Q25).
DIVIDER_MAX_RENDERED_H = 180.0
DIVIDER_MIN_RATIO = 3.5

#: The words a source uses to say "this is a rule, not a picture": in `alt`, in `role`, or in the
#: asset's own identity path. In this corpus the publisher names its dividers
#: (`floating_linebreak_600px`), and a name is the publisher telling us what the asset is.
DIVIDER_WORDS: Final[tuple[str, ...]] = ("linebreak", "divider", "separator", "ornament", "rule")

#: The signals that decide on their own, wherever the block appears. `alt` and `role` are the
#: occurrence's own words; `name` is the asset's identity path, which is the same asset every time.
NAMED_DIVIDER_SIGNALS: Final[tuple[str, ...]] = ("alt", "role", "name")

#: The signal that needs a repeat: the block measures like a rule and this identity already printed.
SHAPE_SIGNAL: Final[str] = "shape"

#: The record for a shape that fired on a repeat. The block passed the same window as a divider
#: shape, and the identity it repeats already printed in this item.
SHAPE_REPEAT_SIGNAL: Final[str] = "shape-repeat"


@dataclass(frozen=True)
class DividerEvidence:
    """Which signal says this occurrence is a divider, and the numbers behind it.

    `signal` is the name of the fact that fired, never a guess: `alt` and `role` are the source's
    own words about the block, `name` is the asset's identity path, `shape` is the picture as the
    reader meets it. `height_px` and `ratio` are the measurement, recorded whenever a shape
    reached the engine — whichever signal fired, so the record carries the numbers instead of
    hiding them behind the wording. They are None only when nothing was measured, and a missing
    measurement is evidence in neither direction.
    """

    signal: str
    height_px: float | None = None
    ratio: float | None = None


def _divider_evidence(
    block: Mapping[str, Any],
    identity: str,
    shape: tuple[int, int] | None,
    column_w: float = 0.0,
) -> DividerEvidence | None:
    """Positive evidence that *this* occurrence is a divider, or None. Never "no caption".

    The names are checked first: they are the publisher saying what the asset is, which outranks a
    measurement of its proportions. The numbers ride along either way.
    """
    ratio: float | None = None
    rendered_h: float | None = None
    if shape is not None:
        width, height = shape
        if width > 0 and height > 0:
            ratio = width / height
            # Rendered, not source: the surface draws a picture at the full column width, so a
            # 600px-wide asset is upscaled to 657.6 and costs the page `column_w * h / w`.
            rendered_h = column_w * height / width if column_w else float(height)
    for signal in ("alt", "role"):
        words = str(block.get(signal) or "").lower()
        if any(word in words for word in DIVIDER_WORDS):
            return DividerEvidence(signal, rendered_h, ratio)
    if any(word in identity.lower() for word in DIVIDER_WORDS):
        return DividerEvidence("name", rendered_h, ratio)
    if ratio is None or rendered_h is None:
        return None
    if ratio >= DIVIDER_MIN_RATIO and rendered_h <= DIVIDER_MAX_RENDERED_H:
        return DividerEvidence(SHAPE_SIGNAL, rendered_h, ratio)
    return None


def _divider_exclusion(
    index: int, identity: str, evidence: DividerEvidence, signal: str, first: int | None = None
) -> Exclusion:
    """The record for one deleted divider: what fired, and the numbers behind it."""
    params: dict[str, Any] = {
        "identity": identity,
        "block": index,
        "height_px": None if evidence.height_px is None else round(evidence.height_px, 1),
        "ratio": None if evidence.ratio is None else round(evidence.ratio, 2),
        "evidence": signal,
    }
    if first is not None:
        params["first_printed_at_block"] = first
    return Exclusion(
        kind="separator",
        start=index,
        end=index + 1,
        reason=Reason("exclusion", "separator.divider", params),
    )


def find_separators(
    body: Sequence[Mapping[str, Any]],
    *,
    suppressed: Container[int] = (),
    shapes: Mapping[int, tuple[int, int]] | None = None,
    column_w: float = 0.0,
    sponsor_identities: Mapping[str, int] | None = None,
) -> tuple[tuple[Exclusion, ...], tuple[Reason, ...]]:
    """The images that do not print, and the repeats that print anyway.

    Three rules, in this order, each needing different evidence (Q25, Q26):

    0. **the advertiser's artwork is not printed again.** `sponsor_identities` maps an identity the
       sponsor detection already excluded — the head banner, or a picture inside a paid run — to
       the block that was excluded first. Every other occurrence of that identity in this item is
       `excluded.sponsor-repeat` with `first_excluded_at_block`, and it is **not** a divider: the
       reader does not see it because we do not print advertisements. The evidence is the first
       exclusion, so this rule invents no second notion of "sponsor";
    1. **the source's name decides on its own**, before either identity rule, for the same reason it
       outranks a shape: the publisher said what the asset is. A paid run may carry the publisher's
       own divider, which makes that divider's identity sponsor evidence too, and the name is what
       settles which reason a reader did not see it;
    2. **a name is a divider wherever it appears** (continuing the rule above): the block's `alt`,
       its `role`, or the asset's identity path names a linebreak, divider, separator, rule or
       ornament, recorded as `separator.divider` with `evidence` = `alt`, `role` or `name`;
    3. **a shape needs a repeat.** A divider shape *as the reader meets it* — rendered aspect ratio
       >= 3.5:1 and rendered height <= 180px (`DIVIDER_MAX_RENDERED_H`, calibrated above) — deletes
       only when this identity **already printed** in this item, recorded `shape-repeat` with
       `first_printed_at_block`. Not source pixels: a 600-wide asset is upscaled to the column, and
       its cost to the page is the upscaled height. One wide screenshot with no name therefore
       prints, and a repeat of one is deleted;

    Identity is **not** evidence of intent (stock-taking §4.1). A chart discussed twice, a map
    repeated beside its own paragraph, a photograph deliberately reused: all repeat an identity and
    are content. So a repeat with no evidence at all prints, recorded as `picture.repeat-kept` with
    the block, the identity and the block whose picture printed first. Absence of a caption or
    credit is **not** evidence either: the frozen image blocks carry no such field.

    An excluded divider is not a picture: it never reaches the picture floor, the lead row or the
    picture accounting, so it sits on neither side of `printed + excluded = source`. An excluded
    sponsor repeat **is** a picture a reader did not get, and the accounting counts it.

    Scope is one item. The same photograph in two stories both prints; that is a curation question
    for the edition. Do not extend this walk past one item.
    """
    sponsors = sponsor_identities or {}
    printed: dict[str, int] = {}
    dropped: list[Exclusion] = []
    kept: list[Reason] = []
    for index, block in enumerate(body):
        ident = _identity_of(block)
        if ident is None or index in suppressed:
            continue
        evidence = _divider_evidence(block, ident, (shapes or {}).get(index), column_w)
        earlier = printed.get(ident)
        first_excluded = sponsors.get(ident)
        if evidence is not None and evidence.signal in NAMED_DIVIDER_SIGNALS:
            # The publisher said what this asset is, and that outranks where it was excluded before:
            # a paid run in `long-read` carries the publisher's own `linebreak` asset, so the
            # divider's identity is sponsor evidence too, and the reason those copies do not print
            # is still that they are rules. It is deleted wherever it appears, and it never becomes
            # the first print a later copy of it repeats.
            dropped.append(_divider_exclusion(index, ident, evidence, evidence.signal))
        elif first_excluded is not None:
            # The advertiser's artwork, met again. Unlike a divider it is a picture the reader did
            # not get, and the record says which exclusion is the evidence rather than inventing a
            # signal of its own.
            dropped.append(
                Exclusion(
                    kind="sponsor-repeat",
                    start=index,
                    end=index + 1,
                    reason=Reason(
                        "exclusion",
                        "excluded.sponsor-repeat",
                        {
                            "identity": ident,
                            "block": index,
                            "first_excluded_at_block": first_excluded,
                        },
                    ),
                )
            )
        elif evidence is not None and earlier is not None:
            # Wide and short, and this identity already printed: the shape is a repeat's mark.
            dropped.append(_divider_exclusion(index, ident, evidence, SHAPE_REPEAT_SIGNAL, earlier))
        elif earlier is None:
            printed[ident] = index
        else:
            kept.append(
                Reason(
                    "repeat",
                    "picture.repeat-kept",
                    {"identity": ident, "block": index, "first_printed_at_block": earlier},
                )
            )
    return tuple(dropped), tuple(kept)


def segment(
    body: Sequence[Mapping[str, Any]],
    *,
    item_title: str = "",
    other_titles: Sequence[tuple[str, str]] = (),
    image_shapes: Mapping[int, tuple[int, int]] | None = None,
    page_h: float = 0.0,
    content_w: float = 0.0,
) -> Segmentation:
    """Partition one item's body into the pieces of material it actually carries.

    `other_titles` is `(item id, title)` for the other items in the material: a heading
    in this payload that repeats a title the material already carries is that item's
    title, not a section of this one. The material states it; this module does not guess
    it from style.
    """
    by_title = {_normalise(title): (item_id, title) for item_id, title in other_titles if title}
    sponsor_rows = find_inline_sponsor(
        body, image_shapes=image_shapes, page_h=page_h, content_w=content_w
    )
    marks: list[_Mark] = []
    # A sponsor unit's row always carries the boundary it heads; the check is here because an
    # exclusion may now claim no boundary at all, and a mark cannot be built without one.
    head = sponsor_rows[0] if sponsor_rows else None
    if head is not None and head.evidence is not None:
        marks.append(
            _Mark(
                KIND_SPONSOR,
                head.start,
                sponsor_rows[-1].end,
                None,
                head.evidence,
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

    segments = _assemble(body, marks, item_title)
    # A divider is decided against what **prints**, so the blocks another rule already dropped are
    # known first: the sponsor unit's rows, and the paid runs the walk above found (`_assemble`
    # gives them kind `sponsor`). An image inside them never printed, so it is not a second time
    # and there is nothing for a divider record to name.
    suppressed = {index for row in sponsor_rows for index in range(row.start, row.end)} | {
        index
        for row in segments
        if row.kind in EXCLUDED_KINDS
        for index in range(row.start, row.end)
    }
    # The sponsor's identities are the ones that detection already excluded — evidence from the
    # first exclusion, not a second notion of "sponsor" (Q26). The lowest block wins: a later
    # occurrence names the first one that was dropped, wherever in the item it sat.
    sponsor_identities: dict[str, int] = {}
    for index in sorted(suppressed):
        ident = _identity_of(body[index])
        if ident is not None and ident not in sponsor_identities:
            sponsor_identities[ident] = index
    separators, repeats_kept = find_separators(
        body,
        suppressed=suppressed,
        shapes=image_shapes,
        column_w=content_w,
        sponsor_identities=sponsor_identities,
    )
    return Segmentation(segments, tuple(gaps), separators + sponsor_rows, repeats_kept)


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
