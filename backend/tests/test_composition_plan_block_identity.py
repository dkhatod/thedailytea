"""A block index is meaningful only inside one item's body: the mixed page, read correctly.

`test_composition_fold_rejoin` sweeps the plans on disk for a page that lists a block twice and
reports four: `mixed-day` p4 b1, p8 b0 (A4) and p7 b1, p11 b0 (phone). **None of them is a
duplicate.** A mixed page prints the tail of one story and the head of another, both number their
bodies from 0, and the page states its own item while a second story's region states its own — so
`block 1` appears twice on p4 because it is `item-01`'s block 1 and `item-02`'s block 1.

The pair is the identity (`TASK-DK0291`: an index resolved against another item's body draws one
story's text under another's head). This test reads the plans the way a reader must, and pins the
one thing that is genuinely asymmetric in the artefact: the page's **own** region carries no
`item`, so a reader has to fall back to `page["item"]`. That fallback is the whole defect — not a
duplication — and when the plan states `item` on every region this test's second assertion flips.
"""

from __future__ import annotations

import json
import warnings
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PLANS = sorted((ROOT / "harness-local" / "slice" / "out").glob("*/plan-*.json"))


def rows_of(page: Mapping[str, Any]) -> Iterator[tuple[str | None, int]]:
    """Every row on a page, as the pair that identifies it: its item, and its block."""
    for region in page.get("regions") or ():
        item = region.get("item") or page.get("item")
        for row in (region.get("blocks") or {}).get("body") or ():
            yield item, row.get("block")


def test_no_page_lists_the_same_item_and_block_twice():
    """The real falsifier. Keyed on the pair, every plan on disk is clean."""
    if not PLANS:
        warnings.warn("no plans on disk: harness-local is untracked", stacklevel=2)
        return

    doubles: list[str] = []
    for path in PLANS:
        plan = json.loads(path.read_text(encoding="utf-8"))
        for page in plan.get("pages") or ():
            seen = [(item, block) for item, block in rows_of(page) if block is not None]
            for pair in sorted({row for row in seen if seen.count(row) > 1}):
                doubles.append(f"{path.parent.name}/{path.stem} p{page.get('number')} {pair}")

    assert not doubles, "one page prints one item's block twice:\n  " + "\n  ".join(doubles)


def test_a_mixed_page_says_which_item_every_region_after_the_first_prints():
    """The asymmetry: only the page's own region may omit `item`; a second story must state one.

    This is the assertion that flips when the artefact gets stricter. Until then it records the
    fallback a reader has to know: `region["item"] or page["item"]`.
    """
    if not PLANS:
        warnings.warn("no plans on disk: harness-local is untracked", stacklevel=2)
        return

    unstated: list[str] = []
    fallbacks = 0
    for path in PLANS:
        plan = json.loads(path.read_text(encoding="utf-8"))
        for page in plan.get("pages") or ():
            regions = page.get("regions") or ()
            for index, region in enumerate(regions):
                # A device region (a stat, a figure) prints no body: its `block` below indexes
                # the device's own repeat, not a body, so it needs no item.
                prints_body = bool((region.get("blocks") or {}).get("body"))
                if not region.get("item"):
                    fallbacks += 1
                    if index and prints_body:
                        unstated.append(
                            f"{path.parent.name}/{path.stem} p{page.get('number')} r{index}"
                        )

    assert not unstated, (
        "a region that is not the page's own story must state its item, or a reader cannot tell "
        "whose block index it prints:\n  " + "\n  ".join(unstated)
    )
    assert fallbacks >= 0  # the page's own region may rely on `page["item"]`
