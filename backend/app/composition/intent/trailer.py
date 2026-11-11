"""The platform's own furniture: how strong the evidence is, and which blocks it may delete.

A newsletter payload ends with the platform's trailer — "Leave a comment", "Share", "Subscribe
now", then a few promo lines. `segments.py` finds where that run **starts and ends**, which is a
claim about a boundary and nothing more: the run also carries ordinary prose and pictures, and in
`long-read` item 0 it carries the item's own photograph. So who leaves the paper is decided here,
**per block**, and the decision is a **confidence**, because a shape that locates a boundary is not
proof about the block it located (TASK-DK0270 review):

* `certain` — the **whole** block is a prompt (`CLOSING_PROMPT`), or the whole block is a list of
  names (`LINK_LINE`, three parts or more). Only this confidence may exclude a block, and it
  prints nothing: the record is `excluded.closing-furniture`.
* `ambiguous` — a prompt-shaped **prefix** (`CLOSING_MARKER`) or a two-part pipe list. The shape
  found the boundary; it says nothing about this block, which prints and is named
  (`exclusion.unresolved`) with the confidence and the shape that fired.

Anchoring only the start is what broke: "Share prices fell 12% after the announcement." and
"In her natural habitat | Getty" are not furniture, and a reader is owed them.

One vocabulary, two anchors: `_PROMPT` is the alternation source, `CLOSING_MARKER` anchors it at
the start of a block and `CLOSING_PROMPT` anchors it over the whole block. `scripts/composition_
workbench/directions.py`'s `CHROME` list is the prototype a test holds the start anchor to.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import Any, Final

from app.composition.intent.credits import credit_of
from app.composition.intent.records import Exclusion, Gap, Segment, block_text
from app.composition.intent.terms import Reason

#: Why a prompt-shaped block in a closing run does not print, and why the block beside it does not
#: get the same treatment. One sentence each, in the record the reader's absence is accounted with.
FURNITURE_WHY: Final[str] = "the platform's prompt, by its own text: not the item's text"
UNRESOLVED_WHY: Final[str] = (
    "inside a closing run and its own text is no prompt: the platform's trailer or the item's "
    "text, and the marker is no evidence about this block"
)

#: The prompts, once. The two patterns below are this alternation with two different anchors: one
#: finds where a run starts, the other proves the whole block. ADR-0068 and the workbench list.
_PROMPT: Final[str] = r"""(?:
        (?:like\s*(?:&|and)\s*)?subscribe\b
      | subscribe\s+(?:now|to|for|here)
      | share(?:\s+(?:this|the)\s+(?:post|article|piece|issue))?
      | leave\s+a\s+comment(?:\s+below)?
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
    )"""

#: The shape that **locates** a closing run: a prompt at the start of a short block. A prefix is a
#: place to look, and that is all it is.
CLOSING_MARKER: Final[re.Pattern[str]] = re.compile(r"(?ix)^\s*" + _PROMPT + r"\b")

#: The shape that **proves** a block is the platform's: the whole block is the prompt, with at most
#: trailing punctuation after it. This is the only closing evidence that may delete a block.
CLOSING_PROMPT: Final[re.Pattern[str]] = re.compile(r"(?ix)^\s*" + _PROMPT + r"[\s.!\u2026]*$")

#: A prompt is a label, not prose. Longer than this and it is a sentence about the
#: platform, which prints where the writer put it. ADR-0068 uses the same reasoning.
CLOSING_MAX_CHARS: Final[int] = 80

#: A link line: short names the platform prints as one block ("YouTube | Apple | Spotify | RSS").
#: Separator **count** is not evidence: "Paris · France · 1944" (a dateline), "The sea | The sky |
#: The shore" (a caption) and "Politics | Money | Sport" (a heading) have the same shape. The shape
#: locates a boundary; deleting the block needs a second, independent fact about *what the parts
#: are* (`_link_line_confidence` names which one).
LINK_LINE: Final[re.Pattern[str]] = re.compile(r"^[^|·]{1,30}(?:\s*[|·]\s*[^|·]{1,30}){1,}$")
LINK_LINE_PARTS: Final[int] = 3
LINK_LINE_SPLIT: Final[re.Pattern[str]] = re.compile(r"\s*[|·]\s*")

#: The platforms a publisher lists its feed on. This is one of the two facts a separator line may
#: rest on: every part is a distribution target, which no dateline, caption or heading is. A
#: closed, audited list, because a wrong entry here deletes a block (`YouTube | Apple | Spotify`
#: stays furniture; "Apple | Pear | Plum" does not become one).
PLATFORMS: Final[frozenset[str]] = frozenset(
    {
        "amazon music",
        "apple",
        "apple music",
        "apple podcasts",
        "bluesky",
        "castbox",
        "deezer",
        "facebook",
        "ghost",
        "google podcasts",
        "iheartradio",
        "instagram",
        "mastodon",
        "npr",
        "overcast",
        "patreon",
        "pocket casts",
        "rss",
        "rss feed",
        "soundcloud",
        "spotify",
        "stitcher",
        "substack",
        "threads",
        "tidal",
        "tiktok",
        "tunein",
        "twitter",
        "youtube",
        "youtube music",
    }
)

#: The two confidences. `CERTAIN` is the only one that may exclude a block.
CERTAIN: Final[str] = "certain"
AMBIGUOUS: Final[str] = "ambiguous"


@dataclass(frozen=True)
class Prompt:
    """What a block's own text says: how strongly, and which rule saw it."""

    confidence: str
    code: str


def prompt_evidence(
    text: str, links: Sequence[Mapping[str, Any]] | None = None
) -> Prompt | None:
    """How strongly this block's own text claims to be the platform's furniture.

    A heading can be closing matter, so the rule reads the text and not the element. `CERTAIN`
    means the whole block is a prompt, or a separator line whose parts are shown to be targets;
    `AMBIGUOUS` means a shape fired and the block says more than the shape covers. None means the
    text says nothing. `links` is the block's own anchor evidence (`ADR-0010 amendment 01`), passed
    only by the pass that decides exclusion: locating a boundary never needs it.
    """
    text = text.strip()
    if not text or len(text) > CLOSING_MAX_CHARS:
        return None
    if CLOSING_PROMPT.match(text):
        return Prompt(CERTAIN, "boundary.closing")
    if CLOSING_MARKER.search(text):
        return Prompt(AMBIGUOUS, "boundary.closing")
    if LINK_LINE.match(text):
        return Prompt(
            _link_line_confidence(text, links), "boundary.closing-link-line"
        )
    return None


def _link_line_confidence(
    text: str, links: Sequence[Mapping[str, Any]] | None
) -> str:
    """Why a separator line may be deleted, and never the shape's own count.

    Two facts, each named: **a target per part** (the block carries an anchor for every part, so
    the line is a list of links, whatever the words are), or **a platform per part** (every part is
    a known distribution name). With neither, the line is `AMBIGUOUS` and prints: a dateline is a
    sentence's citation and a caption is the picture's, and no separator count tells them apart.
    """
    parts = [part.strip() for part in LINK_LINE_SPLIT.split(text.strip())]
    if len(parts) < LINK_LINE_PARTS:
        return AMBIGUOUS
    if links and len(links) == len(parts):
        targets = {normalise(str(link.get("text") or "")) for link in links}
        if all(normalise(part) in targets for part in parts):
            return CERTAIN  # fact 1: every part is a target
    if all(normalise(part) in PLATFORMS for part in parts):
        return CERTAIN  # fact 2: every part is a platform name
    return AMBIGUOUS


#: A publisher's promotional block, by its **own shape**: the whole block is the promotion. Two
#: idioms carry it in the wild — the guide line that ends "... is here.", and the subscriber pitch
#: that opens a newsletter's tail ("... is a subscriber-powered independent miracle. No ads").
#: This is a shape and it decides nothing alone: the run must also sit where a story's opening is
#: (`segments.promo_runs`), which is the second, independent fact. A sentence that merely *ends*
#: with a link is a sentence, and this never looks inside one.
PROMO_END: Final[re.Pattern[str]] = re.compile(r"(?ix)\bis\s+here\s*[.!]?\s*$")
PROMO_START: Final[re.Pattern[str]] = re.compile(
    r"(?ix)^\W{0,2}[^.]{0,120}?\b(?:subscriber[- ]powered|subscriber[- ]supported"
    r"|paid\s+subscriber|no\s+ads)\b"
)

#: A promotion is a line or a short pitch, not an essay. Longer than this and it is a story about
#: the paper, which prints where the writer put it.
PROMO_MAX_CHARS: Final[int] = 320


def promo_evidence(text: str) -> bool:
    """Is this whole block the publisher's promotion, rather than the story's prose?

    `True` means the block's *shape* is a promo idiom. It says nothing about where the block is:
    a promotion in the middle of an article is the writer's sentence about the paper, and the
    position rule (`segments.promo_runs`) is what decides that it is in the way.
    """
    body = " ".join(text.split())
    if not body or len(body) > PROMO_MAX_CHARS:
        return False
    return bool(PROMO_END.search(body) or PROMO_START.match(body))


def normalise(text: str) -> str:
    """One spelling for comparing a part with a name: case, runs of space, trailing stop."""
    return " ".join(text.strip().lower().split()).rstrip(".!\u2026")


def closing_exclusions(
    body: Sequence[Mapping[str, Any]], rows: Sequence[Segment], *, kind: str
) -> tuple[Exclusion, ...]:
    """The blocks inside a closing run whose **own text** is certain furniture.

    One row per contiguous run, carrying the closing boundary as its evidence: the block does not
    print because the whole block is the platform's prompt, and the record names the boundary it
    arrived under (`boundary.closing` or `boundary.closing-link-line`). `AMBIGUOUS` evidence is
    not here: it prints, and `closing_seams` names it.
    """
    found: list[Exclusion] = []
    for row in rows:
        if row.kind != kind:
            continue
        run: list[int] = []
        for index in row.blocks:
            # Two facts, not one. The platform's own text alone was enough to delete an
            # attribution: `item-26` block 8, "In her natural habitat | Getty", sits directly
            # under the wire photograph it names and was removed as "the platform's prompt"
            # (TASK-DK0329). A caption-shaped block bound to the picture above it is that
            # picture's credit and prints; a prompt under no picture is still furniture.
            if credit_of(body[index], body[index - 1] if index else None) is not None:
                if run:
                    found.append(_closing_row(row, run, kind))
                    run = []
                continue
            evidence = prompt_evidence(
                block_text(body[index]), body[index].get("links")
            )
            if evidence is None or evidence.confidence != CERTAIN:
                if run:
                    found.append(_closing_row(row, run, kind))
                    run = []
                continue
            run.append(index)
        if run:
            found.append(_closing_row(row, run, kind))
    return tuple(found)


def _closing_row(row: Segment, run: Sequence[int], kind: str) -> Exclusion:
    return Exclusion(
        kind=kind,
        start=run[0],
        end=run[-1] + 1,
        reason=Reason(
            "exclusion",
            "excluded.closing-furniture",
            {
                "blocks": len(run),
                "marker": row.evidence.params.get("marker"),
                "why": FURNITURE_WHY,
            },
        ),
        evidence=row.evidence,
    )


def closing_seams(
    body: Sequence[Mapping[str, Any]],
    rows: Sequence[Segment],
    claimed: AbstractSet[int],
    *,
    kind: str,
) -> tuple[Gap, ...]:
    """The blocks a closing run carries that its marker does not prove are furniture.

    The run's extent says a boundary is here; it says nothing about a picture or a paragraph
    inside it, and an ambiguous shape says no more. Those blocks keep their owner and print where
    they printed, and each one is named with the confidence it earned and the shape that fired:
    the rules cannot tell the platform's trailer from the item's text, and saying so is the answer
    (TASK-DK0270). A seam per block, because a disposition is per block.
    """
    seams: list[Gap] = []
    for row in rows:
        if row.kind != kind:
            continue
        for index in row.blocks:
            if index in claimed:
                continue
            evidence = prompt_evidence(
                block_text(body[index]), body[index].get("links")
            )
            seams.append(
                Gap(
                    at=index,
                    reason=Reason(
                        "exclusion",
                        "exclusion.unresolved",
                        {
                            "block": index,
                            "marker": row.evidence.params.get("marker"),
                            "on": str(body[index].get("kind") or "unknown"),
                            "confidence": evidence.confidence if evidence else "none",
                            "shape": evidence.code if evidence else None,
                            "why": UNRESOLVED_WHY,
                        },
                    ),
                )
            )
    return tuple(seams)


def promo_runs(
    body: Sequence[Mapping[str, Any]],
    segments: Sequence[Segment],
    *,
    section_kind: str,
    closing_kind: str | None = None,
) -> tuple[Exclusion, ...]:
    """The publisher's promotional run between a story's opening and its first section.

    A **position** fact: the story opens, and a run of promotional lines then takes the paper's
    best space before the story's own first section mark says where the story starts (`DK0314`:
    `long-read` page 1 was four guide lines and a subscriber pitch). Two independent facts make
    one exclusion and neither is enough alone: the block's **shape** is a promotion
    (`trailer.promo_evidence`; a sentence with a link inside it is a sentence, which this never
    inspects), and its **position** is after the opening block and before the first section.

    The opening block is never claimed, whatever its shape: a story that opens on a pointer is a
    story, and emptying it would be the same error pointing the other way. What it does not
    cover: a promotion inside a section, which prints where the writer put it.
    """
    if not segments:
        return ()
    stop = next((row.start for row in segments if row.kind == section_kind), len(body))
    rows: list[Exclusion] = []
    run: list[int] = []
    for index in range(segments[0].start + 1, min(stop, len(body))):
        block = body[index]
        prose = str(block.get("kind") or "") in ("paragraph", "heading")
        if prose and promo_evidence(block_text(block)):
            run.append(index)
            continue
        if run:
            rows.append(_promo_row(segments[0].kind, run, len(body)))
            run = []
    if run:
        rows.append(_promo_row(segments[0].kind, run, len(body)))
    # A **closing** run of the same publisher: the story has ended, and the publisher's own
    # promotion takes the space after it (`boundary.closing`). Same two facts, same detector: the
    # shape is `trailer.promo_evidence`, the position is this run. A picture's credit is not the
    # promotion (its shape is a caption), and the writer's own closing words are not either, so
    # both print. The owner's ruling is one sentence: a publisher's promotion is not the paper's
    # content (ADR-0085).
    for segment in segments:
        if closing_kind is None or segment.kind != closing_kind:
            continue
        run = []
        for index in range(segment.start, min(segment.end, len(body))):
            block = body[index]
            prose = str(block.get("kind") or "") in ("paragraph", "heading")
            if prose and promo_evidence(block_text(block)):
                run.append(index)
                continue
            if run:
                rows.append(_promo_row(closing_kind, run, len(body), position="closing"))
                run = []
        if run:
            rows.append(_promo_row(closing_kind, run, len(body), position="closing"))
    return tuple(rows)


def _promo_row(
    kind: str, run: Sequence[int], blocks: int, *, position: str = "before-first-section"
) -> Exclusion:
    span = [run[0], run[-1] + 1]
    return Exclusion(
        kind=kind,
        start=span[0],
        end=span[1],
        reason=Reason(
            "exclusion",
            "excluded.promo-run",
            {
                "position": position,
                "run": span,
                "blocks": len(run),
                "why": (
                    "the publisher's promotion, before the story's first section"
                    if position == "before-first-section"
                    else "the publisher's promotion, in the closing run of the same publisher"
                ),
            },
        ),
        # The evidence is the exclusion's own record: the position is what located the run, and a
        # second code for it would be a name nothing else uses (`segment.held` does the same).
        evidence=Reason("exclusion", "excluded.promo-run", {"run": span, "of": blocks}),
    )
