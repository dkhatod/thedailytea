"""The platform's own furniture: what it looks like, and which blocks of it a reader is spared.

A newsletter payload ends with the platform's trailer — "Leave a comment", "Share", "Subscribe
now", then a few promo lines. `segments.py` finds where that run **starts and ends**, which is a
claim about a boundary and nothing more: the run also carries ordinary prose and pictures, and in
`long-read` item 0 it carries the item's own photograph. So who leaves the paper is decided here,
**per block**, by the block's own text (TASK-DK0270):

* a block whose own text is a prompt does not print (`excluded.closing-furniture`);
* every other block of the run keeps its owner, prints where it printed, and is named
  (`exclusion.unresolved`) — the marker is no evidence about it.

The vocabulary is `CLOSING_MARKER` and `LINK_LINE`, anchored and short, and it is the only copy:
`scripts/composition_workbench/directions.py`'s `CHROME` list is the prototype a test holds it to.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from typing import Any, Final

from app.composition.intent.records import Exclusion, Gap, Segment, block_text
from app.composition.intent.terms import Reason

#: Why a prompt-shaped block in a closing run does not print, and why the block beside it does not
#: get the same treatment. One sentence each, in the record the reader's absence is accounted with.
FURNITURE_WHY: Final[str] = "the platform's prompt, by its own text: not the item's text"
UNRESOLVED_WHY: Final[str] = (
    "inside a closing run and its own text is no prompt: the platform's trailer or the item's "
    "text, and the marker is no evidence about this block"
)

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

#: A link line: two or more short link names the platform prints as one block
#: ("YouTube | Apple | Spotify | RSS"). It is furniture, not a sentence, so it is a
#: closing boundary wherever it appears.
LINK_LINE: Final[re.Pattern[str]] = re.compile(r"^[^|·]{1,30}(?:\s*[|·]\s*[^|·]{1,30}){1,}$")


def prompt_rule(text: str) -> str | None:
    """The closing rule this block's own text fires, or None.

    A heading can be closing matter, so the rule reads the text and not the element. The pattern
    is anchored and the text must be short: a sentence that merely mentions subscribing is prose.
    """
    text = text.strip()
    if not text or len(text) > CLOSING_MAX_CHARS:
        return None
    if CLOSING_MARKER.search(text):
        return "boundary.closing"
    if LINK_LINE.match(text):
        return "boundary.closing-link-line"
    return None


def closing_exclusions(
    body: Sequence[Mapping[str, Any]], rows: Sequence[Segment], *, kind: str
) -> tuple[Exclusion, ...]:
    """The blocks inside a closing run whose **own text** is a platform prompt.

    One row per contiguous run of prompts, carrying the closing boundary as its evidence: the
    block does not print because the prompt is the platform's, and the record names the boundary
    it arrived under (`boundary.closing` or `boundary.closing-link-line`). The predicate is
    `prompt_rule`, the same anchored vocabulary that opened the run, so there is one notion of
    "prompt" and no second list to drift.
    """
    found: list[Exclusion] = []
    for row in rows:
        if row.kind != kind:
            continue
        run: list[int] = []
        for index in row.blocks:
            if prompt_rule(block_text(body[index])) is None:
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
    """The blocks a closing run carries that its marker is no evidence about.

    The run's extent says a boundary is here; it says nothing about a picture or a paragraph
    inside it. Those keep their owner and print where they printed, and each one is named: the
    rules cannot tell the platform's trailer from the item's text, and saying so is the answer
    (TASK-DK0270). A seam per block, because a disposition is per block.
    """
    seams: list[Gap] = []
    for row in rows:
        if row.kind != kind:
            continue
        for index in row.blocks:
            if index in claimed:
                continue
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
                            "why": UNRESOLVED_WHY,
                        },
                    ),
                )
            )
    return tuple(seams)
