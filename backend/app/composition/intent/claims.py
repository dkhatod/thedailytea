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
    item: str | None = None,
) -> dict[str, Any]:
    """One disagreement: which count, what the record says, what the source says, which blocks."""
    gap = {
        "what": what,
        "kind": kind,
        "record": record,
        "measured": measured,
        "blocks": list(blocks),
    }
    if item is not None:
        gap["item"] = item
    return gap


def _lead_item(plan: Mapping[str, Any]) -> str:
    """The item a page with no `item` of its own belongs to: the lead's."""
    lead = plan.get("lead")
    return str((lead or {}).get("item") or "") if isinstance(lead, Mapping) else ""


def _item_of(record: Mapping[str, Any], fallback: str) -> str:
    """Which item a page or a ledger speaks for. One record, one item (TASK-DK0291)."""
    return str(record.get("item") or fallback)


def _occurrences(
    pages: Sequence[Mapping[str, Any]], lead: str
) -> dict[tuple[str, int], dict[str, Any]]:
    """How often each source block of each item reaches a page, and whether it is its own split.

    A paragraph may print as fragments, and each row says so in its own record
    (`part: {index, of}`): the fragments of one block are one occurrence of that block. Any other
    repeat — the same complete block twice — is the same material counted twice, which a set
    cannot see (S2 finding 3, class 7).

    **The item is part of the key.** Block numbers are per item, so an edition that prints
    `item-01` after `item-00` has two blocks numbered 0 that are not the same block: counting the
    number alone called a whole second story a duplicate of the first (TASK-DK0301).
    """
    found: dict[tuple[str, int], dict[str, Any]] = {}
    for page in pages:
        page_item = _item_of(page, lead)
        for region in page.get("regions") or ():
            # The **region** states whose body its rows index, and the page's item is the fallback
            # for a legacy plan whose regions state none (`TASK-DK0291`). Reading the page's item
            # first collapsed two bodies on one page onto one key: every block of the second story
            # became a duplicate of the first, and every block only the second printed became a
            # loss — `image-heavy phone` reported three of each (DK0345).
            item = _item_of(region, page_item)
            for row in (region.get("blocks") or {}).get("body") or ():
                block = row.get("block")
                if block is None:
                    continue
                part = row.get("part") or {}
                of = int(part.get("of") or 1)
                index = int(part.get("index") or 1)
                state = found.setdefault(
                    (item, int(block)), {"rows": 0, "of": 1, "parts": set()}
                )
                state["rows"] += 1
                state["of"] = max(state["of"], of)
                state["parts"].add(index)
    return found


def _held_items(plan: Mapping[str, Any]) -> frozenset[str]:
    """The items the edition states it holds: accounted, never lost.

    A held story reached no page on purpose, and the plan says so with its cost in `held`. Its
    source blocks are still in a ledger — the contract paginated the story before the budget
    refused it, so the file exists — and comparing them with a plan that prints them nowhere
    reported a whole story as a silent omission: `long-read phone lost-block [0,1,6,...]` named
    eleven blocks of a held `item-09`. A denominator carries its item, and a held item is
    accounted. Block-level exclusions need nothing here: those rows are already on the `excluded`
    side of the same ledger.

    `held_omitted` needs nothing either: it carries the titles of held stories whose *list* found
    no page, and every one of those items is already in `held`.
    """
    return frozenset(
        str(row["item"])
        for row in plan.get("held") or ()
        if isinstance(row, Mapping) and row.get("item")
    )


def accounting_balance(
    plan: Mapping[str, Any], ledger: Mapping[str, Any]
) -> dict[str, Any]:
    """One item's ledger against the plan's sums: the shape a caller with one file has."""
    return accounting_balance_of(plan, (ledger,))


def accounting_balance_of(
    plan: Mapping[str, Any], ledgers: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """The plan's own sums against the item ledgers' counts, both sides written down.

    `accounting` says "printed + excluded = source, by check" and nothing performed that check
    against the ledger, so a lost or a duplicated block left the summary short and the manifest
    filed a number nobody had compared. Each disagreement names the count, and the block where a
    block is what disagrees. A record that does not close may not be filed as a number.

    **The ledgers are the edition's items, and the plan's sums are the edition's.** An edition may
    print several items (`TASK-DK0291`), and a block number is per item: block 0 of `item-01` is
    not block 0 of `item-00`. Comparing a two-item plan against the lead's ledger alone reported a
    whole second story as a duplicate of the first, three blocks at a time (`TASK-DK0301`). So the
    counts are keyed by item, and the totals are the sum over every item the pages carry.

    Counts are counts of **occurrences**: a block split across a page break prints its fragments,
    and the plan's own `part` record says how many to expect (`reconcile` remains the authority on
    what each fragment says; this is the accounting's own count).

    **The comparison runs on the items the plan prints.** An item the plan holds is accounted, not
    missing: its ledger exists because the contract paginated it, and a story held for the budget
    reached no page on purpose. Counting it read a complete paper as one with eleven lost blocks
    (`long-read phone`), which is worse than silence — a checker that cries loss on a paper that
    lost nothing teaches its reader to ignore it.
    """
    lead = _lead_item(plan)
    occurrences = _occurrences(plan.get("pages") or (), lead)
    on_page = set(occurrences)
    held = _held_items(plan)
    printed = [one for one in ledgers if _item_of(one, lead) not in held]
    reading = {
        (_item_of(one, lead), int(row["block"]))
        for one in printed
        for row in one.get("reading") or ()
    }
    excluded = {
        (_item_of(one, lead), int(row["block"]))
        for one in printed
        for row in one.get("excluded") or ()
    }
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
    for what, lost in (
        ("lost-block", sorted(reading - on_page)),
        ("unledgered-block", sorted(on_page - reading - excluded)),
        ("printed-but-excluded", sorted(excluded & on_page)),
    ):
        if lost:
            gaps.append(_gap(what, None, None, [block for _, block in lost]))
    # A block reaches a page once, or as the fragments its own record declares — never twice in
    # full. Both directions are named: too many rows is a duplication, too few is a lost fragment.
    for (item, block), state in sorted(occurrences.items()):
        declared = sorted(state["parts"])
        if state["rows"] == state["of"] and declared == list(range(1, state["of"] + 1)):
            continue
        gaps.append(
            _gap(
                "duplicated-block" if state["rows"] > state["of"] else "lost-fragment",
                state["rows"],
                state["of"],
                [block],
                item=item or None,
            )
        )
    return {"closes": not gaps, "sums": sums, "ledger": measured, "gaps": gaps,
            "held": sorted(held)}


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
