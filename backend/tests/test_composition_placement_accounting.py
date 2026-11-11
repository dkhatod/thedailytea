"""Every source block has exactly one disposition, and the accounting is compared with it.

The edition's accounting was derived from the pages: `holds.closes` priced **every index printed
on the pages a story appears on** against that story's own segmentation. A page can hold two
bodies (`placement.opening_join`), so `image-heavy` phone priced `item-01`'s opening rows against
`item-00`'s segments — and priced `item-01`'s own blocks against nothing at all, because the page
that took them was not in `item-01`'s list. The plan said `printed 42 / excluded 5` where the
ledgers said `44 / 3` (TASK-DK0347).

**The check this module is.** The totals are an identity, not evidence: `holds.accounted` derives
`excluded = source - printed`, so a paper that loses a block and a paper that accounts for it both
close on 47. This module therefore asks the **source** first, and asks the suspect nothing:

1. every `(item, block)` in the source is printed **once** — counted by walking `Page.placements`
   with multiplicity, so a block drawn twice is two rows and not one;
2. or it is a paragraph the paginator continued, drawn as two halves on the two pages the
   `paragraph.continued` record names — the one case where one block prints in two pieces;
3. or it has one recorded non-print disposition: an exclusion that names it, a `held` record for
   its item, or an `unresolved` seam at its index;
4. and nothing is in no category at all.

Then — and only then — the dispositions are compared with the plan's accounting and with each
item's ledger, field by field. A doctored edition, one exclusion deleted, must go red naming the
block; a check that asked `accounted()` would still read 47 and say nothing.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

from app.composition.intent import build_intent
from app.composition.intent.contract import Contract
from app.composition.intent.ledger import emission_ledger
from app.composition.intent.voice import plan_shapes

FREEZE = Path(__file__).resolve().parents[2] / "harness-local" / "freeze"


def edition(snapshot: str, shape: str) -> Contract:
    """The contract this engine builds for a frozen day, with the sequence that names its pages."""
    path = FREEZE / snapshot / "material.json"
    if not path.exists():
        pytest.skip(f"harness-local/freeze/{snapshot} is absent: no corpus in this checkout")
    material = json.loads(path.read_text())
    sequence = plan_shapes(material, (shape,))[shape]
    return build_intent(material, shape=shape, sequence=sequence)


@dataclass(frozen=True)
class Dispositions:
    """Every source block's answer, read from the placements and the records themselves."""

    printed: dict[tuple[str, int], tuple[int, ...]]
    excluded: dict[tuple[str, int], str]
    held: dict[tuple[str, int], str]
    unresolved: dict[tuple[str, int], str]
    faults: tuple[str, ...]


def dispositions(contract: Contract) -> Dispositions:
    """What happened to every `(item, block)`, and every complaint the source can see.

    `printed` keeps the page numbers, in order and with multiplicity: a block printed twice is two
    entries, and the check below decides whether two is the paragraph's two halves or a duplicate.
    `excluded` names the reason code of the row that took the block out, `held` the record of an
    item held whole, `unresolved` a seam at that index. `Gap` carries no item (`records.Gap`), so a
    seam is attributed to the block index alone — the one attribution this model cannot make.
    """
    lead = contract.lead.item
    printed: dict[tuple[str, int], list[int]] = defaultdict(list)
    for page in contract.pages:
        for placed in page.placements:
            item = placed.item or lead
            for span in placed.ranges:
                for index in range(span.start, span.end):
                    printed[(item, index)].append(page.number)
    excluded = {
        (row.item or lead, index): row.reason.code
        for row in contract.exclusions
        for index in range(row.start, row.end)
    }
    seams = {gap.at: gap.reason.code for gap in contract.unresolved}
    held_items = {row.item: row.reason.code for row in contract.held}
    faults: list[str] = []
    bodies = {str(row["id"]): row["body"] for row in contract.source["items"]}
    held: dict[tuple[str, int], str] = {}
    unresolved: dict[tuple[str, int], str] = {}
    for item, body in bodies.items():
        for index in range(len(body)):
            key = (item, index)
            pages = printed.get(key, [])
            if pages:
                # A seam at a block that prints is the boundary question the rules could not
                # decide, and the block still printed: it is not a non-print disposition.
                if key in excluded:
                    faults.append(f"{item} {index}: printed and excluded")
                if not _halves_ok(contract, key, pages):
                    faults.append(
                        f"{item} {index}: printed {len(pages)} times, on pages {pages}, "
                        "with no paragraph.continued record naming them"
                    )
                continue
            if key in excluded:
                if item in held_items:
                    faults.append(f"{item} {index}: excluded and its item is held")
                continue
            if item in held_items:
                held[key] = held_items[item]
                continue
            if index in seams:
                unresolved[key] = seams[index]
                continue
            faults.append(f"{item} {index}: printed nowhere and recorded nowhere")
    return Dispositions(
        printed={key: tuple(pages) for key, pages in printed.items()},
        excluded=excluded,
        held=held,
        unresolved=unresolved,
        faults=tuple(faults),
    )


def _halves_ok(contract: Contract, key: tuple[str, int], pages: list[int]) -> bool:
    """Are these two printings the two halves of one continued paragraph?

    One block, drawn in two pieces: the record names the block and the two pages, and each of those
    pages carries a placement of **this** item. That last clause is what stops two items' block 5,
    continued on the same pair of pages, from vouching for each other.
    """
    item, index = key
    if len(pages) == 1:
        return True
    if len(pages) != 2 or pages[0] == pages[1]:
        return False
    carried = {
        page.number: {placed.item for placed in page.placements}
        for page in contract.pages
        if page.number in pages
    }
    if any(item not in carried.get(number, set()) for number in pages):
        return False
    return any(
        finding.code == "paragraph.continued"
        and int(finding.params.get("block", -1)) == index
        and sorted([int(finding.params["from_page"]), int(finding.params["to_page"])])
        == sorted(pages)
        for finding in contract.findings
    )


def counted(found: Dispositions) -> dict[str, int]:
    """The dispositions as the three counts the accounting states: printed, excluded, held."""
    return {
        "printed": len(found.printed),
        "excluded": len(found.excluded),
        "held": len(found.held) + len(found.unresolved),
    }


def test_image_heavy_phone_closes_on_44_printed_and_3_excluded():
    """The measured case (TASK-DK0347): the plan said 42/5, the ledgers said 44/3."""
    contract = edition("image-heavy", "phone")
    found = dispositions(contract)
    assert found.faults == (), found.faults
    totals = counted(found)
    accounting = contract.accounting
    assert sum(row["printed"] for row in accounting.values()) == totals["printed"] == 44
    assert sum(row["excluded"] for row in accounting.values()) == totals["excluded"] == 3
    # And the ledgers, item by item: the second body's opening rows are printed, not excluded.
    for item in ("item-00", "item-01"):
        ledger = emission_ledger(contract, item)
        mine = {key for key in found.printed if key[0] == item}
        assert len(mine) == len(ledger.reading) + len(ledger.unresolved), item
        assert {key for key in found.excluded if key[0] == item} == {
            (item, row.block) for row in ledger.excluded
        }, item


def test_a_page_that_carries_two_bodies_loses_nothing_and_repeats_nothing():
    """Sibling: the shared page itself, read block by block, for both items on it."""
    contract = edition("image-heavy", "phone")
    found = dispositions(contract)
    (shared,) = [page for page in contract.pages if page.extra]
    (opening,) = shared.extra
    assert opening.item != shared.item
    # Every row the opening carries is printed exactly once, at its own index in its own body.
    moved = {index for span in opening.ranges for index in range(span.start, span.end)}
    assert moved, "the opening carries rows"
    for index in moved:
        assert found.printed[(opening.item, index)] == (shared.number,), (
            opening.item,
            index,
        )
    # And the page's own body is untouched: no row of it is printed twice by the move.
    for span in shared.ranges:
        for index in range(span.start, span.end):
            assert len(found.printed[(shared.item, index)]) <= 2, index
    assert not [fault for fault in found.faults if "twice" not in fault], found.faults


def test_the_accounting_and_the_ledgers_agree_on_every_frozen_day():
    """Every item, every block: the dispositions and the counts that state them, on both papers."""
    checked = 0
    for snapshot in ("long-read", "image-heavy", "sparse"):
        for shape in ("a4", "phone"):
            contract = edition(snapshot, shape)
            found = dispositions(contract)
            assert found.faults == (), f"{snapshot} {shape}: {found.faults}"
            totals = counted(found)
            accounting = contract.accounting
            assert sum(row["printed"] for row in accounting.values()) == totals["printed"], (
                snapshot,
                shape,
            )
            assert sum(row["excluded"] for row in accounting.values()) == totals["excluded"], (
                snapshot,
                shape,
            )
            for item in (str(row["id"]) for row in contract.source["items"]):
                ledger = emission_ledger(contract, item)
                printed = {key for key in found.printed if key[0] == item}
                excluded = {key for key in found.excluded if key[0] == item}
                assert len(printed) == len(ledger.reading) + len(ledger.unresolved), (
                    snapshot,
                    shape,
                    item,
                )
                assert {row.block for row in ledger.excluded} == {key[1] for key in excluded}, (
                    snapshot,
                    shape,
                    item,
                )
            checked += 1
    assert checked == 6, checked


def test_a_deleted_exclusion_is_named_even_though_the_totals_still_close():
    """The falsifier's second direction: a block that prints nowhere and is recorded nowhere."""
    contract = edition("image-heavy", "phone")
    clean = dispositions(contract)
    assert clean.faults == (), clean.faults
    # One exclusion deleted, and the block it named is not printed: the totals still read 47,
    # because `accounted` derives `excluded = source - printed` from the pages either way.
    (lost,) = [
        row
        for row in contract.exclusions
        if (row.item or contract.lead.item) == "item-00" and row.start == 2
    ]
    doctored = replace(
        contract, exclusions=tuple(row for row in contract.exclusions if row is not lost)
    )
    found = dispositions(doctored)
    named = {
        index
        for index in range(lost.start, lost.end)
        if (lost.item or contract.lead.item) == "item-00"
    }
    assert named, lost
    for index in sorted(named):
        assert any(
            fault.startswith(f"item-00 {index}: printed nowhere and recorded nowhere")
            for fault in found.faults
        ), (index, found.faults)
    assert counted(found)["excluded"] == counted(clean)["excluded"] - len(named), (
        counted(found),
        counted(clean),
    )
    # The totals still close: the doctored edition prints the same paper, one record short.
    assert sum(row["source"] for row in doctored.accounting.values()) == sum(
        row["source"] for row in contract.accounting.values()
    )


def test_the_accounting_agrees_with_the_dispositions_kind_by_kind():
    """Field by field, at the granularity the accounting states: one row per kind of material.

    Totals can agree on a paper that is wrong (`image-heavy` phone read `printed 42 / excluded 5`
    against a ledger of `44 / 3`, and `42 + 5 == 44 + 3`). This reads the kind the **segmentation**
    gives each block, counts each block's disposition under that kind, and compares the whole row —
    `source`, `printed` and `excluded` — with the row the contract states.
    """
    for snapshot, shape in (("image-heavy", "phone"), ("long-read", "a4"), ("image-heavy", "a4")):
        contract = edition(snapshot, shape)
        found = dispositions(contract)
        assert found.faults == (), (snapshot, shape, found.faults)
        kinds = {
            (item, index): segment.kind
            for item, segmentation in contract.segmentations.items()
            for segment in segmentation.segments
            for index in segment.blocks
        }
        mine: dict[str, dict[str, int]] = {}
        for key, kind in kinds.items():
            row = mine.setdefault(kind, {"source": 0, "printed": 0, "excluded": 0})
            row["source"] += 1
            row["printed" if key in found.printed else "excluded"] += 1
        for kind, row in mine.items():
            assert row == contract.accounting[kind], (snapshot, shape, kind, row)
        # No kind is stated by the contract that the source does not account for, and no block of
        # an item the edition placed is missing from a segmentation.
        assert set(mine) == {kind for kind, row in contract.accounting.items() if row["source"]}, (
            snapshot,
            shape,
        )
        placed = {
            (str(item["id"]), index)
            for item in contract.source["items"]
            if str(item["id"]) in contract.segmentations
            for index in range(len(item["body"]))
        }
        assert placed == set(kinds), (snapshot, shape, sorted(placed - set(kinds))[:5])


def test_a_page_lists_the_same_blocks_its_ranges_and_placements_name():
    """Two statements of one page's rows — `blocks` and `ranges` — and they agree.

    `Page.blocks` is the order the paginator put the rows down; `ranges` is the source spans they
    came from. The accounting reads `ranges`, the drawing reads `blocks`, so a drift between them
    is a block priced but not drawn, or drawn but not priced.
    """
    for snapshot, shape in (("image-heavy", "phone"), ("long-read", "a4")):
        contract = edition(snapshot, shape)
        for page in contract.pages:
            for placed in page.placements:
                named = {index for span in placed.ranges for index in range(span.start, span.end)}
                assert set(placed.blocks) <= named, (snapshot, page.number, placed.item)
                assert max(Counter(placed.blocks).values(), default=0) <= 2, page.number
