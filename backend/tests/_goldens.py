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
ONE_ITEM: Mapping[tuple[str, str], str] = {
    ("long-read", "a4"): "607158573bbe9561",
    ("long-read", "phone"): "302ab19682b194c6",
    ("image-heavy", "a4"): "4509e3c6f3595146",
    ("image-heavy", "phone"): "ff1ca54eb6266037",
    ("sparse", "a4"): "d6ef41feee9fd2f5",
    ("sparse", "phone"): "46506220e36cad86",
}


def digest(plan: Mapping[str, Any]) -> str:
    """The plan's digest: everything it says, key order irrelevant."""
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()[:16]
