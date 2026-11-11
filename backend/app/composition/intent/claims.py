"""Hold the record's claims to the measurements that are supposed to produce them.

A record is a claim about measurement, not a summary of intent: a number it states was compared
with its source before it was written, and a statement it cannot compare is absent rather than
zero. These are the comparisons that make the composed record auditable — the trial balance that
must close before the books are filed.

Three of them, each with the failure it exists to catch:

* `accounting_balance` — the plan's own sums against the source ledger's counts, so a lost or a
  duplicated block cannot pass as a summary (`accounting` promised "by check" and nothing
  performed it);
* `continuation_cause` — why the edition continues, counted from the reasons its pages state, so
  a code derived from the page count cannot say "capacity" about a page that broke for a picture.

Prose here is diagnostic. No consumer reads it; a reader reads the codes and the counts.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any, Final

#: The three sums `accounting` promises per segment kind. Named once, so the claim and the
#: comparison that holds it cannot drift apart.
ACCOUNTING_SUMS: Final[tuple[str, ...]] = ("source", "printed", "excluded")


def _gap(
    what: str,
    record: int | None,
    measured: int | None,
    blocks: Sequence[int] = (),
    *,
    kind: str | None = None,
) -> dict[str, Any]:
    """One disagreement: which count, what the record says, what the source says, which blocks."""
    return {
        "what": what,
        "kind": kind,
        "record": record,
        "measured": measured,
        "blocks": list(blocks),
    }


def accounting_balance(
    plan: Mapping[str, Any], ledger: Mapping[str, Any]
) -> dict[str, Any]:
    """The plan's own sums against the source ledger's counts, both sides written down.

    `accounting` says "printed + excluded = source, by check" and nothing performed that check
    against the ledger, so a lost or a duplicated block left the summary short and the manifest
    filed a number nobody had compared. Each disagreement names the count, and the block where a
    block is what disagrees. A record that does not close may not be filed as a number.
    """
    rows = [
        row
        for page in plan.get("pages") or ()
        for region in page.get("regions") or ()
        for row in (region.get("blocks") or {}).get("body") or ()
    ]
    on_page = {row.get("block") for row in rows if row.get("block") is not None}
    reading = {row.get("block") for row in ledger.get("reading") or ()}
    excluded = {row.get("block") for row in ledger.get("excluded") or ()}
    accounting = plan.get("accounting") or {}
    gaps: list[dict[str, Any]] = []
    # One kind against its own three numbers: the promise a segment kind makes to itself.
    for kind, row in sorted(accounting.items()):
        rest = int(row.get("printed", 0)) + int(row.get("excluded", 0))
        if int(row.get("source", 0)) != rest:
            gaps.append(_gap("printed+excluded", int(row.get("source", 0)), rest, kind=kind))
    sums = {
        sum_name: sum(int(row.get(sum_name, 0)) for row in accounting.values())
        for sum_name in ACCOUNTING_SUMS
    }
    # The whole record against the source ledger, count for count, then block for block.
    measured = {
        "source": len(reading | excluded),
        "printed": len(reading),
        "excluded": len(excluded),
    }
    for sum_name in ACCOUNTING_SUMS:
        if sums[sum_name] != measured[sum_name]:
            gaps.append(_gap(sum_name, sums[sum_name], measured[sum_name]))
    # A block with no page and a page with no source block are two different losses.
    for what, blocks in (
        ("lost-block", sorted(reading - on_page)),
        ("unledgered-block", sorted(on_page - reading - excluded)),
        ("printed-but-excluded", sorted(excluded & on_page)),
    ):
        if blocks:
            gaps.append(_gap(what, None, None, blocks))
    return {"closes": not gaps, "sums": sums, "ledger": measured, "gaps": gaps}


def accounting_gaps(
    plan: Mapping[str, Any], ledger: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """The comparisons that disagree. Empty means the record closes against its source."""
    return accounting_balance(plan, ledger)["gaps"]


def continuation_cause(pages: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Why the edition continues, held to the reasons the pages state.

    The structure device's continuation reason is derived from `len(pages) > 1`, so its code says
    the break was by capacity on an edition whose pages ended for a picture, a widow or a
    heading. This counts the reason each content page carries: one reason for every content page
    is a cause and is named, more than one is not a cause, and then the counts are the whole
    claim. The close page is not a content page; its reason is that the edition ended.
    """
    reasons = [
        str((page.get("reason") or {}).get("code") or "")
        for page in pages
        if page.get("role") != "close"
    ]
    breaks = Counter(code for code in reasons if code)
    return {
        "pages": len(reasons),
        "breaks": dict(sorted(breaks.items())),
        "cause": next(iter(breaks)) if len(breaks) == 1 else None,
    }
