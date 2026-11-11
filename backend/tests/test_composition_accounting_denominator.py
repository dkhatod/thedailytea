"""The accounting's denominator: the ledger side compares only the items the plan prints.

The trial balance compared every ledger it was handed with every block the plan prints. A story
the plan **holds** has a ledger — the contract paginated it before the budget refused it, and a
ledger file outlives the composition that wrote it — so a complete paper was read as one with
eleven lost blocks:

    accounting: long-read phone lost-block records None, the ledger says None block(s)
      [0,1,6,7,8,9,10,11,12,13,14]

Those blocks are held `item-09`'s, and the plan says so in `held`. A denominator carries its item,
and a held item is accounted. A checker that cries loss on a paper that lost nothing teaches its
reader to ignore it, which is how the real omission gets through (class 9 and the `15 of 45`
denominator, three rounds running).

Both directions are asserted, because one alone cannot tell accounting from loss: a held item
reports **zero** lost blocks, and one block genuinely removed from the plan reports **exactly that
one**, by number.
"""

from __future__ import annotations

from typing import Any

from app.composition.intent import build_intent, emission_ledger, surface_plan
from app.composition.intent.claims import accounting_balance_of
from tests._multi import day, filling_lead, item


def ledgers_of(material: dict[str, Any]) -> list[dict[str, Any]]:
    """One ledger per item the composition prints, as the manifest reads them from disk."""
    contract = build_intent(material)
    return [
        emission_ledger(contract, name).as_dict()
        for name in sorted({page.item for page in contract.pages if page.item})
    ]


def lost_blocks(balance: dict[str, Any]) -> list[int]:
    """The blocks the balance calls lost, as one flat list: what a `lost-block` gap names."""
    return [
        block
        for gap in balance["gaps"]
        if gap["what"] == "lost-block"
        for block in gap["blocks"]
    ]


def test_a_plan_that_holds_a_story_reports_no_lost_block():
    """A held item is accounted, not missing: its ledger's blocks are subtracted, not counted.

    The held item's ledger here is a real one — the same item composed by an edition that prints
    it, which is exactly the file on disk after a budget cut. Pairing it with a plan that holds
    the item is the state the phone reached, and it must close.
    """
    plan = surface_plan(build_intent(day(filling_lead(), item("next", blocks=2))))
    held = [row["item"] for row in plan["held"]]
    assert held == ["item-big"], "the fixture must hold a story, or this test proves nothing"

    printed = ledgers_of(day(filling_lead(), item("next", blocks=2)))
    also_printed = ledgers_of(day(item("big", blocks=13), item("next", blocks=2)))
    stale = [one for one in also_printed if one["item"] in held]
    assert stale and stale[0]["reading"], (
        "the held item's ledger must carry reading rows, or there is nothing to subtract"
    )

    balance = accounting_balance_of(plan, [*printed, *stale])

    assert balance["closes"] is True, balance["gaps"]
    assert lost_blocks(balance) == [], "a held story is accounted, never lost"
    assert balance["held"] == ["item-big"], "the record says what it subtracted"
    assert balance["sums"] == balance["ledger"], (balance["sums"], balance["ledger"])


def test_a_block_removed_from_the_plan_is_reported_by_its_own_number():
    """The other direction: a block the plan really dropped is named, and only that one.

    Without this half the check could pass by counting nothing at all, which is the failure mode
    the fix invites. One row leaves the plan; the balance names its block and no other.
    """
    material = day(item("big", blocks=6), item("next", blocks=2))
    plan = surface_plan(build_intent(material))
    ledgers = ledgers_of(material)
    assert accounting_balance_of(plan, ledgers)["closes"] is True, "the unmutated pair closes"

    rows = plan["pages"][0]["regions"][0]["blocks"]["body"]
    dropped = rows.pop(1)["block"]

    balance = accounting_balance_of(plan, ledgers)

    assert balance["closes"] is False, "a removed block cannot close"
    assert lost_blocks(balance) == [dropped], (
        f"the balance must name block {dropped} and nothing else: {balance['gaps']}"
    )
