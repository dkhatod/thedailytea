"""A hold is a decision about the finished edition, taken from the pages that print.

`folding.earn_pages` holds a page of furniture that has no page of its own to join: its blocks leave
the paper and `segment.held` names the page they left. That decision is made mid-fold, before the
last renumbering, and it is the *record* that outlives the page — so it can outlive the reason too:
once a page keeps the material a hold removed, the blocks are printed and held at once, and the
accounting claims one block in two columns (TASK-DK0287, `long-read` phone block 49).

So the hold is read again here, against the pages the edition actually prints: a hold stands only if
**no** page prints any of its blocks. A partial hold is not narrowed — it is dropped, and the
unprinted blocks then surface as `body.omitted`, which is a finding rather than a claim.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.composition.intent.pagination import Fitted
from app.composition.intent.terms import Finding

HELD: str = "segment.held"


def holds(
    findings: Sequence[Finding], pages: Sequence[Fitted]
) -> tuple[tuple[Finding, ...], frozenset[int]]:
    """(the records that still hold, the blocks they hold).

    One question, asked once: does any page print this hold's blocks? If it does, the hold is not a
    fact about the edition and its record is dropped; if nothing prints them, the hold stands and
    its blocks are the edition's exclusions.
    """
    printed = {block for page in pages for block in page.blocks}
    kept: list[Finding] = []
    held: set[int] = set()
    for finding in findings:
        if finding.code != HELD:
            kept.append(finding)
            continue
        blocks = tuple(int(block) for block in finding.params.get("blocks") or ())
        if any(block in printed for block in blocks):
            continue
        held.update(blocks)
        kept.append(finding)
    return tuple(kept), frozenset(held)
