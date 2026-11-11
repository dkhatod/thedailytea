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


def _occurrences(rows: Sequence[Mapping[str, Any]]) -> dict[int, dict[str, Any]]:
    """How many times each source block reaches a page, and whether that is its own split.

    A paragraph may print as fragments, and each row says so in its own record
    (`part: {index, of}`): the fragments of one block are one occurrence of that block. Any other
    repeat — the same complete block twice — is the same material counted twice, which a set
    cannot see (S2 finding 3, class 7).
    """
    found: dict[int, dict[str, Any]] = {}
    for row in rows:
        block = row.get("block")
        if block is None:
            continue
        part = row.get("part") or {}
        of = int(part.get("of") or 1)
        index = int(part.get("index") or 1)
        row_state = found.setdefault(block, {"rows": 0, "of": 1, "parts": set()})
        row_state["rows"] += 1
        row_state["of"] = max(row_state["of"], of)
        row_state["parts"].add(index)
    return found


def accounting_balance(
    plan: Mapping[str, Any], ledger: Mapping[str, Any]
) -> dict[str, Any]:
    """The plan's own sums against the source ledger's counts, both sides written down.

    `accounting` says "printed + excluded = source, by check" and nothing performed that check
    against the ledger, so a lost or a duplicated block left the summary short and the manifest
    filed a number nobody had compared. Each disagreement names the count, and the block where a
    block is what disagrees. A record that does not close may not be filed as a number.

    Counts are counts of **occurrences**: a block split across a page break prints its fragments,
    and the plan's own `part` record says how many to expect (`reconcile` remains the authority on
    what each fragment says; this is the accounting's own count).
    """
    rows = [
        row
        for page in plan.get("pages") or ()
        for region in page.get("regions") or ()
        for row in (region.get("blocks") or {}).get("body") or ()
    ]
    occurrences = _occurrences(rows)
    on_page = set(occurrences)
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
    # A block reaches a page once, or as the fragments its own record declares — never twice in
    # full. Both directions are named: too many rows is a duplication, too few is a lost fragment.
    for block, state in sorted(occurrences.items()):
        declared = sorted(state["parts"])
        if state["rows"] == state["of"] and declared == list(range(1, state["of"] + 1)):
            continue
        gaps.append(
            _gap(
                "duplicated-block" if state["rows"] > state["of"] else "lost-fragment",
                state["rows"],
                state["of"],
                [block],
            )
        )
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
    heading. This counts the reason each content page carries, and names a cause only when there
    is a continuation to explain and **every** content page states one reason: one voice and one
    silence is not agreement, and a single page has no continuation to explain. Otherwise the
    tally is the whole claim, and `cause` is null. The close page is not a content page; its
    reason is that the edition ended.
    """
    reasons = [
        str((page.get("reason") or {}).get("code") or "")
        for page in pages
        if page.get("role") != "close"
    ]
    unreasoned = sum(1 for code in reasons if not code)
    breaks = Counter(code for code in reasons if code)
    unanimous = len(reasons) > 1 and unreasoned == 0 and len(breaks) == 1
    return {
        "pages": len(reasons),
        "breaks": dict(sorted(breaks.items())),
        "unreasoned": unreasoned,
        "cause": next(iter(breaks)) if unanimous else None,
    }
