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

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.composition.intent.pagination import Fitted
from app.composition.intent.segments import Exclusion, Gap, Segmentation
from app.composition.intent.terms import Finding, Reason

HELD: str = "segment.held"


def held_blocks_of(exclusions: Sequence[Exclusion]) -> frozenset[int]:
    """The blocks a hold took out of the paper, read from the exclusions it made."""
    return frozenset(
        block
        for row in exclusions
        for block in getattr(row, "blocks", ())
        if getattr(getattr(row, "reason", None), "code", "") == HELD
    )


def accounted(accounting: Mapping[str, Mapping[str, int]]) -> dict[str, dict[str, int]]:
    """The accounting after the pages: what the reader did not get is what did not print.

    `segmentation.accounting` counts only the blocks its own rules dropped, so a block the fold held
    after placement — or one a closing run's seam named but no page took — is counted in *neither*
    column and the round stops closing against its ledger (`image-heavy` a4: excluded 2, the ledger
    says 4). A hold is decided from the pages, so the closure is too: `excluded = source - printed`.
    Every block behind that number still carries its own record, which the plan's checks assert.
    """
    rows = {kind: dict(row) for kind, row in accounting.items()}
    for row in rows.values():
        row["excluded"] = row.get("source", 0) - row.get("printed", 0)
    return rows


def closes(
    segmentation: Segmentation, printed: Iterable[int]
) -> dict[str, dict[str, int]]:
    """What the edition closes on: the pages decide printed, and the closure decides excluded.

    One call, so a reader of the contract cannot take `segmentation.accounting` — the count taken
    before the pages decided — by mistake.

    `printed` is the indices the **owning body's** placements print, never every index printed on
    the pages that body appears on: a page can hold two pieces (`placement.opening_join`), and an
    index is meaningful only inside its own body. Pricing a shared page's rows against this
    segmentation counted the neighbour's rows twice and this body's exclusions as printed, so
    `image-heavy` phone closed `printed 42 / excluded 5` against a ledger of `44 / 3`
    (TASK-DK0347). `Page.placements` decides which body owns a row; this reads that answer.
    """
    return accounted(segmentation.accounting(printed))


def settled(gaps: Sequence[Gap], held: frozenset[int]) -> tuple[Gap, ...]:
    """The seams that still stand: a held block is excluded, not unresolved.

    One block carries one disposition. `segmentation` marks a block of a closing run that prints
    `exclusion.unresolved`; a block the fold then held is out of the paper, so its seam is a second
    answer to the same question (TASK-DK0290). The plan's `unresolved` lists and the report's
    `unresolved_boundaries` read this instead of the raw gaps.
    """
    return tuple(gap for gap in gaps if gap.at not in held)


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


@dataclass(frozen=True)
class Held:
    """An item this edition did not print, named rather than dropped."""

    item: str
    title: str
    reason: Reason

    def as_dict(self) -> dict[str, Any]:
        return {"item": self.item, "title": self.title, "reason": self.reason.as_dict()}


def held_needs_block(
    *,
    item: str,
    title: str,
    blocks: int,
    pages: int,
    budget: int,
    remaining: int,
    passed_over: Sequence[int] = (),
) -> Held:
    """A story held whole (TASK-DK0300): the pages it needs, the ceiling, and what was left.

    A story is not cut to fit the room that happens to remain - an unfinished article is not a
    story - so the record states the three numbers a reviewer needs to see why it did not print.
    """
    return Held(
        item=item,
        title=title,
        reason=Reason(
            "held",
            "held.needs-block",
            {
                "blocks": blocks,
                "pages": pages,
                "budget": budget,
                "remaining": remaining,
                "why": "the story does not fit whole in the pages the edition has left",
                # A lead candidate that could not finish is named here, so the record says which
                # story the edition passed over and why (TASK-DK0300).
                **({"passed_over": list(passed_over)} if passed_over else {}),
            },
        ),
    )
