"""The manifest's accounting keys a block by its item, so two stories on one page do not collide.

`scripts/slice/manifest.py` reads a plan whose pages may carry a **second placement**: `block 0` of
one story and `block 0` of another. A block index is meaningful only inside one body
(`TASK-DK0291`), and an accounting that keys on the index alone reported a duplicate that does not
exist and a lost block that was never lost — `image-heavy phone`, in the measured round.

`by_body` splits such a page into one pseudo-page per body, so the accounting sees two bodies and
each body's own indices. The sibling test draws a **genuine** duplicate — the same item's same block
twice on one page — so the fix cannot pass by making the check quiet.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "backend"))

from slice.manifest import by_body  # noqa: E402

from app.composition.intent.claims import accounting_balance_of  # noqa: E402


def row(block: int) -> dict:
    return {"block": block, "kind": "paragraph", "text": f"Block {block}."}


def page(*regions: dict, item: str = "item-a") -> dict:
    return {"number": 1, "item": item, "regions": list(regions)}


def region(item: str | None, *blocks: int) -> dict:
    return {
        **({"item": item} if item else {}),
        "blocks": {"body": [row(block) for block in blocks]},
    }


def plan(*pages: dict) -> dict:
    return {
        "lead": {"item": "item-a", "title": "A"},
        "pages": list(pages),
        "accounting": {"paragraph": {"source": 5, "printed": 5, "excluded": 0}},
        "held": [],
    }


def ledger(item: str, *blocks: int) -> dict:
    return {"item": item, "reading": [{"block": block} for block in blocks], "excluded": []}


def test_a_page_that_prints_two_stories_reports_no_duplicate_and_no_loss():
    """The durable half: **without `by_body`**, one page carrying two bodies has no collision.

    `claims._occurrences` keys an occurrence on the region's item, falling back to the page's, so
    `block 0` of one story and `block 0` of another are two occurrences of two blocks. This reads
    the plan the accounting is actually given, not the manifest's split of it.
    """
    shared = plan(page(region(None, 0), region("item-b", 0, 1), region(None, 2, 3)))
    ledgers = (ledger("item-a", 0, 2, 3), ledger("item-b", 0, 1))

    gaps = accounting_balance_of(shared, ledgers)["gaps"]

    assert gaps == [], gaps


def test_the_page_item_is_still_the_fallback_when_a_region_states_none():
    """Every region silent: the page speaks for all of them, exactly as before the fix."""
    silent = plan(page(region(None, 0, 1), region(None, 2)))
    silent["accounting"] = {"paragraph": {"source": 3, "printed": 3, "excluded": 0}}
    ledgers = (ledger("item-a", 0, 1, 2),)

    gaps = accounting_balance_of(silent, ledgers)["gaps"]

    assert gaps == [], gaps


def test_a_page_split_per_body_is_still_harmless():
    """The manifest's workaround, kept until it can be removed with a clean round behind it."""
    shared = plan(page(region(None, 0), region("item-b", 0, 1), region(None, 2, 3)))
    ledgers = (ledger("item-a", 0, 2, 3), ledger("item-b", 0, 1))

    assert accounting_balance_of(by_body(shared), ledgers)["gaps"] == []


def test_the_same_item_and_block_twice_still_reddens():
    """The sibling: a genuine duplicate must survive the fix, or the check has gone quiet."""
    twice = plan(page(region(None, 0, 0, 1, 2)))
    twice["accounting"] = {"paragraph": {"source": 3, "printed": 3, "excluded": 0}}
    ledgers = (ledger("item-a", 0, 1, 2),)

    gaps = accounting_balance_of(by_body(twice), ledgers)["gaps"]

    codes = [gap["what"] for gap in gaps]
    assert "duplicated-block" in codes, codes
    assert any(gap.get("blocks") == [0] for gap in gaps), gaps
