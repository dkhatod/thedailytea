"""The plan goldens: what an edition prints, pinned by digest.

ADR-0071's build row 7 asks for "critic terms + goldens — the loop". This is that set, started by
accident and kept on purpose: the six digests below were taken at `1bd07a9`, **before** `Page.item`
existed, so they pin the paper as it printed rather than a shape someone wrote down afterwards.

A golden is a claim about a *whole plan*: a page count, a head, a row, a device, a reason. One row
moved changes the digest, which is the property a refactor needs and a page count cannot give.

`#: **All six moved at `DK0340`**, and a plan now states its **curve**: how many sheets of each
#: movement an edition spent, and the two ends of the day by their own numbers. The movement of a
#: few pages moved with it, because `quiet` can fire now — the plan computed a page's movement
#: before the step it reads, so no page could ever be quiet (`sparse` and `long-read` phone each
#: carry a `page.paced-short` page). `image-heavy` phone and `directory` phone gained a showcase:
#: a page whose next page opens a new story states why it carries no opening instead of reading
#: `deeper`. Reader-visible: the curve is new, and one page in each of those two editions is
#: named for what it wanted.
#: **All six moved at `DK0340`, again**, for one new record: every plan now states `index` —
#: what leads, what is inside, and what the edition held back, with each listing's page read from
#: the finished sheets. No page drew differently; the plan says what it is.
#: **All six moved at `DK0340` for the index sheet**: a planned edition now carries a folio that
#: says what is inside it, before the close, so every planned plan gained a page. The no-sequence
#: paper is untouched (`NO_SEQUENCE` is unmoved): a sheet is a decision a **sequence** makes.
ONE_ITEM` is the regression net for the multi-item loop (TASK-DK0291): a material with one item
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
#: **All six moved at `DK0341` turn C**, and the four rows added are the whole of it: a page states
#: its `movement` (`showcase|deeper|quiet|close`), the rows its nameplate costs (`masthead_rows`),
#: the head step's own height (`head_px`) and, on a showcase page with one placement, why it
#: carries no opening (`showcase_reason`). Measured, not assumed: strip those four keys from the
#: new plan and the digest is the old one, on all six (5a5a6338, bc3219db, b4006aea, 86aa8f08,
#: 3045b05b, 1ee4b414). Turn A's and turn B's rows were identical on this side of the change.
#:
#: **All six moved at `DK0339`**, and the floor is why: a picture may not be reduced below
#: 200px on either paper (140 on the phone, 184.1 on A4). Two rows changed and they are worth
#: telling apart. Every plan states its `geometry.picture_floor_px`, so every digest moved; in
#: `sparse` (no pictures at all) and `long-read` phone that declaration is the **only** row that
#: did. In `image-heavy` a4 the plate that drew 193.7px is now deferred and prints whole on the
#: next page, and on `image-heavy` phone the 142.5px plate does the same and the edition gains a
#: page (11 -> 12). Those two are the reader-visible change; the rest is the declaration.
#:
#: **All six moved again, and it is four commits, measured one at a time.** The pin was written at
#: `ed7fcf5e` and never re-taken through the twenty-five commits that followed, so it is not one
#: defect's digest: it is four. A leaf diff of `long-read` a4's one-item plan from `ed7fcf5e` to
#: `HEAD` splits into exactly these and no others (`0158f880` -> `HEAD` differs by **0** leaves, so
#: `4379aa65`, `5791e4dd` and the test-only commits did not touch a one-item plan at all):
#:
#: * `d77b9979` — **3** leaves, all `index.rows`, `index.more`, `index.showing`: the index line
#:   states the rows it needs, so the index page says how many stories it shows and how many more
#:   there are (`TASK-DK0351`).
#: * `2f52d4a3` — **75** leaves, all `pages[].head` (40) and `pages[].regions[]` (35): the head is
#:   a box per role — `step`, `px`, `lines`, `h_px`, `measure_px` — where every page used to state
#:   45px. The key is added on every page, and the regions gain their own box.
#: * `55af33a3` — **42** leaves: `pages[].regions[]` body rows (18), `pages[].reason` (11),
#:   `pagination.pages[]` (3), `pages[].shrunk` (2), `curve.quietest` (2), `pages[].used_px` (2),
#:   `pages[].passages` (2), `pages[].counts` (1). `CHARS_PER_EM` is measured at 0.473, not
#:   guessed at 0.5, so every block estimate and every break it sets moves. This is also the one
#:   reader-visible page count in the six: `long-read` phone **14 -> 13**.
#: * `0158f880` — **40** leaves, all `pages[].head`: the head's own residual, and the front's cap.
#:
#: The page counts are the reader's share of the change: 8, **13** (was 14), 7, 12, 1, 1. Five of
#: the six page counts did not move, which is what a re-pin over estimates looks like.
#:
#: **All six moved at `TASK-DK0347` by exactly three fields per page**, and a leaf diff proves it:
#: `pages[].font_px`, `pages[].row_px` and `pages[].masthead_px` (24 leaves on `long-read` a4's
#: eight pages, 3 per page, and nothing else differs). Each page now states the **unit it is
#: measured and drawn in** (`furniture.page_unit`: the size its role draws at and its leading —
#: 15 and 22.5 here, one pair per paper today, stated per page because the page is the author) and
#: the **crown** its nameplate reserves in px. A no-sequence plan has no stance, so it states no
#: dateline and its `masthead_rows` is the 8 it always was; page counts are unchanged: 8, 13, 7,
#: 12, 1, 1.
#: **Two moved at `TASK-DK0347`: the index names the pieces a reader can turn to.** The index was
#: read from each page's own `segment`, and a page's segment is the identity of the item it is
#: numbered for — so a sheet that opened a second story at its foot listed nothing, and the folio was
#: the page the item's *section* began on. The record now reads the regions the sheets draw. On
#: `long-read` a4 and phone that changes 21 leaves, all `index`: `inside` **5 -> 1** (the five were
#: one item's sections — `1 — Sacred margins`, `2 — A clout-hungry ouroboros`, ... — and a listing is
#: an item, not a section), `lead.kind` `section -> lede`, and `rows`/`showing`/`more` 2/5/0 -> 0/0/1
#: (ADR-0047: one section pays no row, so nothing is drawn and the record says one is left over).
#: Page counts do not move: 8, 13, 7, 12, 1, 1. The other four digests are unchanged — those plans
#: already listed one item.
#:
#: **All six moved again at `d02d067e`**, and the cause is a missing statement rather than a change of
#: rule: the **index** and **close** sheets printed rows they never charged. Their leading, counts and
#: archive cost were stated nowhere, so `pages[].used_px` read `0.0` on a page that drew a listing, and
#: any checker reading the plan saw a free page. `intent/sheets.py` now writes the parts
#: (`entries_px`, `counts_px`, `links_px`, `briefs_px`) and makes `used_px` their sum, so an index or a
#: close states its height like every other sheet. The witness at `e402c73e`: two leaves per moved plan
#: (`pages[i].used_px`, `pages[i].sheet_px`), with front/reading `used_px`, pagination, the curve, the
#: steps and the movements unmoved. Page counts do not move.
#:
#: A digest can only say *that* something moved; the justification for a pin is the sentence above and
#: the diff it names. Re-pinning without that sentence is how a golden becomes a rubber stamp.
ONE_ITEM: Mapping[tuple[str, str], str] = {
    ("long-read", "a4"): "05eeca2ad2663439",
    ("long-read", "phone"): "ded6957f3c61b99e",
    ("image-heavy", "a4"): "2edb56b6306bc347",
    ("image-heavy", "phone"): "8c89689006fef194",
    ("sparse", "a4"): "4a310eef3c0a9b6b",
    ("sparse", "phone"): "7ce9365edaaa9c9b",
}


def digest(plan: Mapping[str, Any]) -> str:
    """The plan's digest: everything it says, key order irrelevant."""
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()[:16]
