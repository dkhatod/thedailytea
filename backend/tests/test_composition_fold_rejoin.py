"""The fold re-joins a continued block, so merging two pages cannot duplicate a paragraph.

A continued paragraph prints half on one page and half on the next, and the paginator puts the
block's index on both pages. The fold then merges a thin tail page into the page before it, and a
merge that simply concatenates the two row lists lists that block **twice, in full** — the reader
meets the same paragraph on one sheet, and `body.duplicated` reports what the fold itself created
(`long-read phone`, block 12 of `item-26`, `page.folded` page 3 into 15).

So the fold's question is not "dedupe the list": it is *what does the merged sheet print?* The two
halves are one row now, and `PageIdentity.merged_with` already says so in the merged **key**.
This is the same fact applied to the rows, so the key and the page agree.

The three falsifiers, and the reason each is needed:

1. a fold that merges a tail page into its head page lists the block **once**;
2. a legitimate thin page still folds — the fix may not simply stop folding;
3. the sweep: every folded page in the plans on disk lists no block twice, and the count of folds
   and re-joins is reported so a fold that silently stopped re-joining is visible.
"""

from __future__ import annotations

import json
import warnings
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from app.composition.intent.folding import earn_pages
from app.composition.intent.geometry import A4
from app.composition.intent.pagination import Fitted, PageFit
from app.composition.intent.terms import Reason
from tests._fold_support import stated

ROOT = Path(__file__).resolve().parents[2]


def paragraphs(*blocks: int, story: str = "lead") -> dict[int, tuple[str, str, str | None]]:
    return dict.fromkeys(blocks, (story, "paragraph", None))


def split_pair(*, tail_px: float = 45.0) -> tuple[PageFit, dict[int, Any]]:
    """Pages 3 and 4 of one story: block 12 is split across them, and page 4 is 3% full."""
    head = Fitted(
        3, (10, 11, 12), A4.capacity(1) - tail_px, 0.0, Reason("break", "break.capacity", {})
    )
    tail = Fitted(4, (12, 13), tail_px, 0.0, Reason("break", "break.capacity", {}))
    stated_pair = {
        3: stated((10, 11, 12), fragments=((12, 0, 12),)),
        4: stated((12, 13), fragments=((12, 1, 12),)),
    }
    return PageFit((head, tail), ()), stated_pair


def fold(page_identities: dict[int, Any] | None) -> PageFit:
    fit, identities = split_pair()
    return earn_pages(
        fit,
        owner=paragraphs(10, 11, 12, 13),
        box=A4,
        page_identities=identities if page_identities is None else page_identities,
    )


def folded(fit: PageFit) -> list[Mapping[str, Any]]:
    return [row.params for row in fit.findings if row.code == "page.folded"]


def test_a_fold_that_merges_a_split_paragraph_lists_it_once():
    """Falsifier 1: the two halves are one row on the one sheet, in the stated case."""
    fit = fold(page_identities=None)

    assert folded(fit), "the fixture must fold, or this test proves nothing"
    merged = fit.pages[0]
    assert merged.blocks.count(12) == 1, (
        f"block 12 is on both merged pages and must print once: {merged.blocks}"
    )
    assert merged.blocks == (10, 11, 12, 13), merged.blocks
    assert len(set(merged.blocks)) == len(merged.blocks), "no block twice on the merged sheet"


def test_a_fold_of_pages_that_state_no_fragments_still_joins_the_seam():
    """The stated fragments are evidence, not a precondition: a page built by hand states none, and
    the seam still says which block was continued — the previous page's last row is the folded
    page's first. Without this the unstated fold keeps the duplication and nobody notices."""
    fit = fold(page_identities={})

    assert folded(fit), "the fixture must fold"
    assert fit.pages[0].blocks == (10, 11, 12, 13), fit.pages[0].blocks


def test_a_thin_page_that_continues_the_same_story_still_folds():
    """Falsifier 2: the rule repairs a merge, it does not stop merging.

    A page 3% full that continues the story is exactly what a fold is for; if the re-join made the
    fold refuse, the paper would carry a sheet holding one line.
    """
    fit = fold(page_identities=None)

    assert [row["blocks"] for row in folded(fit)] == [[12, 13]], folded(fit)
    assert len(fit.pages) == 1, [page.number for page in fit.pages]


def test_no_folded_page_in_the_plans_on_disk_lists_a_block_twice():
    """Falsifier 3: the sweep, over every plan this checkout holds.

    A fold that stopped re-joining would show here as a page whose body lists one block twice. The
    counts of folds and of re-joins are reported, because a sweep that finds nothing is
    indistinguishable from a sweep that looked at nothing.
    """
    plans = sorted((ROOT / "harness-local" / "slice" / "out").glob("*/plan-*.json"))
    if not plans:
        warnings.warn(
            "no plans on disk: the fold sweep looked at nothing (harness-local is untracked)",
            stacklevel=2,
        )
        return

    doubles: list[str] = []
    folds = 0
    for path in plans:
        plan = json.loads(path.read_text(encoding="utf-8"))
        for page in plan.get("pages") or ():
            # A block index is meaningful only inside ONE item's body (TASK-DK0291). A mixed page
            # prints the tail of one story and the head of another, and both number from 0: reading
            # the index alone reported four duplicates in `mixed-day` that do not exist. The page
            # states its own item; a second story's region states its own. The pair is the identity.
            rows = [
                (region.get("item") or page.get("item"), row.get("block"))
                for region in page.get("regions") or ()
                for row in (region.get("blocks") or {}).get("body") or ()
            ]
            reason = (page.get("reason") or {}).get("code")
            if reason == "break.folded":
                folds += 1
            seen = [row for row in rows if row[1] is not None]
            repeated = {row for row in seen if seen.count(row) > 1}
            for item, block in sorted(repeated, key=lambda row: (str(row[0]), row[1])):
                doubles.append(
                    f"{path.parent.name}/{path.stem} p{page.get('number')} {item} b{block}"
                )

    assert not doubles, "a page lists one block more than once:\n  " + "\n  ".join(doubles)
    warnings.warn(
        f"fold sweep: {len(plans)} plans, {folds} folded page(s), no block listed twice",
        stacklevel=2,
    )
