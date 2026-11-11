"""The plan goldens: what an edition prints, pinned by digest.

ADR-0071's build row 7 asks for "critic terms + goldens — the loop". This is that set, started by
accident and kept on purpose: the six digests below were taken at `1bd07a9`, **before** `Page.item`
existed, so they pin the paper as it printed rather than a shape someone wrote down afterwards.

A golden is a claim about a *whole plan*: a page count, a head, a row, a device, a reason. One row
moved changes the digest, which is the property a refactor needs and a page count cannot give.

`ONE_ITEM` is the regression net for the multi-item loop (TASK-DK0291): a material with one item
must keep printing exactly this. Four-item material gets its own digests, taken once, when the loop
is the behaviour rather than the change under test.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

#: One item's plan, per snapshot and shape, before the edition could print more than one.
#:
#: **Re-pinned once, at `73a7b62`, and the reason is measured, not assumed.** The one-item plan
#: gained `pages[].item` — the item each page belongs to (TASK-DK0291) — and that is the whole of
#: the difference: `columns` has been in `geometry` since `60aafa3`, the reserve table is
#: unchanged, and these plans carry no `body_grid` at all, because a plan that cuts no sequence
#: chooses no columns (`TASK-DK0298`). A digest diff between `73a7b62~1` and its child shows
#: `ADDED pages[i].item` and nothing else. Do not re-pin again without a second reason, in the
#: commit that earns it.
#:
#: **Re-pinned again, four of six, at `DK0317`.** Two rules changed the pages: measured block
#: heights are converted from the drawn column to the planner's measure (2.08x on A4, so a
#: two-column page stops believing it holds half the text it does), and the banker cuts the
#: following paragraph rather than moving it whole (a page a paragraph short otherwise). `sparse`
#: is unchanged: one page, one column, no measurement and no cut.
#:
#: **Re-pinned again, all six, at `DK0314`.** A publisher's promotional run between a story's
#: opening and its first section is held with a reason naming the position, so a plan no longer
#: prints `… is here.` guide lines on page one, and every image row now states the deferral record
#: it earned (`deferred_from_page`, `deferred_for_reader_start`). Both are the plan saying more,
#: not pagination drifting: the four snapshots' page counts are reported in the commit.
#:
#: **Re-pinned again, at `DK0300`, for one shape: `long-read` phone.** A story prints whole or it
#: is held, so a one-item edition whose story exceeds the ceiling now prints the held list and
#: nothing else: this story needs 16 pages and the edition has 15, so the plan is one close page
#: carrying `held.needs-block` and no page of the story. The other five digests are unchanged,
#: because no other one-item snapshot is near the ceiling.
#:
#: **Re-pinned again, for two phone shapes (`long-read`, `image-heavy`), at `DK0312`.** A publisher
#: label prints at most once on a page and never on two pages in a row, so those two plans lost the
#: repeated `Also from this publisher` chip on their consecutive closing pages. The four A4 digests
#: are unchanged: their one-item plans carry no repeated label on consecutive pages.
#:
#: **Re-pinned again, all six, at `DK0326`** — the page box states the body the page draws (15px in
#: a 22.5px line, 42.2 characters a drawn column, an 11.7px paragraph gap) instead of 18/27 and
#: 35.2. The page counts, which is the whole of the change a reader meets: `long-read` a4 11 -> 8,
#: phone 16 -> 14; `image-heavy` a4 9 -> 7, phone 12 -> 10; `sparse` one page on both, its
#: `used_px` and every `geometry` number moved. Every height the plan estimates is the drawn one,
#: so no key was added or removed — the estimate-driven rows and the reserve table moved with it.
#: Held back one commit on purpose: `long-read`'s plan was the input to `DK0327`'s label ruling, and
#: a digest over it would have pinned a chip the owner has since removed.
#:
#: **Two of six moved at `DK0338`**, and only the two with a list in them: `image-heavy` a4
#: `bdb88bb5` -> `2faddea9` and phone `cf0b1e62` -> `8bcff943` (11 pages, was 10). A list is now
#: wrapped by its words instead of charged two lines an item — the phone page 7 that drew 18 lines
#: and was charged 6. `long-read` and `sparse` are unchanged, which is what a fix at one source
#: looks like: they carry no list that wraps past two lines.
ONE_ITEM: Mapping[tuple[str, str], str] = {
    ("long-read", "a4"): "a4f118e7d66f216e",
    ("long-read", "phone"): "1cee30f0aeea8961",
    ("image-heavy", "a4"): "2faddea91c2b2190",
    ("image-heavy", "phone"): "8bcff943d8f50858",
    ("sparse", "a4"): "d62d1278deee4bf9",
    ("sparse", "phone"): "92b8ff7a8ba68d55",
}


def digest(plan: Mapping[str, Any]) -> str:
    """The plan's digest: everything it says, key order irrelevant."""
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()[:16]
