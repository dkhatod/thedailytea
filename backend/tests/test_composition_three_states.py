"""Every per-item tally needs three states: printed, excluded, held.

`6c8a1965` fixed one of them. `long-read phone` reported eleven lost blocks that were a **held**
story's: the comparison had two states — printed and excluded — and a held item falls in neither,
so it read as loss. The general rule, applied here as falsifiers rather than as a note in a
commit: **any per-item comparison needs all three states**, and a tally with two is the
denominator bug waiting to be written.

The audit, and what each one answers today:

| tally | printed | excluded | held |
|---|---|---|---|
| `claims.accounting_balance_of` | plan pages | ledger `excluded` | **subtracted** (this batch) |
| `claims._occurrences` | plan pages only, by construction | not an occurrence | not an occurrence |
| `ledger.emission_ledger` | pages -> `reading` | `exclusions` -> `excluded` |
  `held` -> `omissions` |
| `ledger._compare_omissions` | the plan's printed list | — | `held` + `held_omitted` |

Two tallies are two-state and are **not** in this batch's files, so they are named and left alone:
`contract.py`'s `body.omitted` (`source - rows - excluded`, guarded only by "an item with no page
is skipped", so a held item that keeps its pages would report every block it did not print), and
`holds.accounted` (`excluded = source - printed`, which labels a held block "excluded" on purpose —
TASK-DK0290 — but is a two-state label on a three-state fact).

Each falsifier below is one fixture and one sentence: a held item changes nothing, an excluded
block is never lost, and a dropped block is named.
"""

from __future__ import annotations

from typing import Any

from app.composition.intent import build_intent, emission_ledger, surface_plan
from app.composition.intent.claims import accounting_balance_of
from tests._multi import day, filling_lead, item


def paragraph(text: str) -> dict[str, Any]:
    return {"kind": "paragraph", "text": text}


def story(*, with_divider: bool = False) -> dict[str, Any]:
    """One item whose fourth block is a named divider: excluded, never printed, never lost."""
    body = [
        paragraph(f"Paragraph {n} of the piece, long enough to be a sentence.") for n in range(4)
    ]
    if with_divider:
        body[2] = {
            "kind": "image",
            "url": "https://example.invalid/rule.png",
            "alt": "A divider rule between sections",
        }
    return {
        "schema": 1,
        "name": "three-states",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "The only story",
                "source": "The Harbour Gazette",
                "byline": "A. Correspondent",
                "deck": "",
                "kind": "article",
                "url": "https://example.invalid/one",
                "body": body,
                "image": None,
            }
        ],
    }


def gaps_of(balance: dict[str, Any], what: str) -> list[Any]:
    return [gap for gap in balance["gaps"] if gap["what"] == what]


# I · held: an item the plan holds adds nothing to any per-item tally --------------------------


def test_a_held_item_is_an_omission_and_never_a_reading():
    """`emission_ledger` already has the third state: a held item prints nothing, so it reads
    nothing, and its blocks arrive as the omissions the plan names — not as unresolved rows and
    not as reading the reconciliation would then call lost."""
    contract = build_intent(day(filling_lead(), item("next", blocks=2)))
    held = [row.item for row in contract.held]
    assert held == ["item-big"], "the fixture must hold a story"

    ledger = emission_ledger(contract, "item-big")

    assert ledger.reading == (), "a held item prints no block, so it reads none"
    assert ledger.unresolved == (), "a held item is not an unsupported kind"
    assert [omission.item for omission in ledger.omissions] == ["item-big"]
    assert ledger.excluded == (), "held is not excluded: they are two states with two records"


def test_a_held_item_adds_no_occurrence_and_no_duplicate_to_the_tally():
    """`_occurrences` counts rows that reached a page. A held item's ledger has none, so the
    edition's tally neither duplicates nor drops anything on its behalf."""
    contract = build_intent(day(filling_lead(), item("next", blocks=2)))
    plan = surface_plan(contract)
    ledgers = [
        emission_ledger(contract, name).as_dict()
        for name in sorted({page.item for page in contract.pages if page.item})
    ]
    # The stale-ledger state the phone hit: a file for the item the plan holds.
    stale = emission_ledger(build_intent(day(item("big", blocks=13))), "item-big").as_dict()

    balance = accounting_balance_of(plan, [*ledgers, stale])

    assert balance["closes"] is True, balance["gaps"]
    assert not gaps_of(balance, "lost-block")
    assert not gaps_of(balance, "lost-fragment"), "a held item's blocks are not lost fragments"
    assert not gaps_of(balance, "duplicated-block"), "nor duplicates of the printed story's"


# E · excluded: a block with a reason is accounted, and never reported as lost -----------------


def test_an_excluded_block_is_excluded_and_not_unresolved():
    """The excluded state, at the ledger: the divider has its own record and its own side."""
    contract = build_intent(story(with_divider=True))
    ledger = emission_ledger(contract)

    assert [row.block for row in ledger.excluded] == [2], "the divider is excluded, by block"
    assert ledger.unresolved == (), "an excluded block is not an unresolved kind"
    assert 2 not in {row.block for row in ledger.reading}, "and it did not print"


def test_an_excluded_block_is_not_a_lost_block():
    """The excluded state, at the balance: the comparison subtracts what the plan excluded, so a
    block with a reason cannot be counted as material the reader lost."""
    material = story(with_divider=True)
    contract = build_intent(material)
    plan = surface_plan(contract)
    ledgers = [emission_ledger(contract).as_dict()]

    balance = accounting_balance_of(plan, ledgers)

    assert balance["closes"] is True, balance["gaps"]
    assert balance["sums"]["excluded"] == 1, "one block left the paper with a reason"
    assert not gaps_of(balance, "lost-block")
    assert not gaps_of(balance, "printed-but-excluded")


# D · dropped: the third state's absence is still named, by block -------------------------------


def test_a_dropped_block_is_the_only_thing_a_three_state_tally_calls_lost():
    """All three states present, one block removed from the plan: exactly that block is named.

    Without this, the two falsifiers above could be satisfied by a tally that counts nothing.
    """
    material = story(with_divider=True)
    contract = build_intent(material)
    plan = surface_plan(contract)
    ledgers = [emission_ledger(contract).as_dict()]
    assert accounting_balance_of(plan, ledgers)["closes"] is True

    rows = plan["pages"][0]["regions"][0]["blocks"]["body"]
    dropped = next(row["block"] for row in rows if row["block"] not in (2,))

    rows[:] = [row for row in rows if row["block"] != dropped]

    balance = accounting_balance_of(plan, ledgers)

    assert balance["closes"] is False
    assert [gap["blocks"] for gap in gaps_of(balance, "lost-block")] == [[dropped]], (
        f"a dropped block is named by its number: {balance['gaps']}"
    )
