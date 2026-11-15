---
id: TASK-DK0353
title: "Take the 1004.5px hole on image-heavy A4 p11"
owner: "Dhruv Khatod"
branch: "feat/composition-overhaul"
base: "b7d4aba1"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"
depends_on: ["TASK-DK0352"]
created: "2026-11-12"
updated: "2026-11-12"
---
## Goal
`image-heavy` A4 page 11 ends **1004.5px** short (capacity 1501.3, used 496.8) and the next page opens
`item-00`: a story's worth of room, with a story waiting for it. The producer must either take that
story's opening on p11 or state, with numbers, the rule that stops it.
## Why it is open, and what answers it
Measured by TASK-DK0352 after the em factor became the target's measured 0.473: the opening producer
now fires twice on `long-read` A4 (p6 with 323.6px of room, p13 with 187.2px) and twice on
`image-heavy`, so it is not asleep. p11 is the largest genuine hole on any frozen day, four times the
room it took on p6, and it did not move. `test_composition_shared_page.py` has no case this size.
## Non-goals
No change to `backend/app/composition/intent/furniture.py`'s measure or head model, and none to the
stance files: the measure is settled. Not the index sheet and not the close.
## Definition
- **Assumptions and readings:** "a placement opportunity" is the empty-space ledger's second class
  (`docs/studies/empty-space-ledger.md`): eligible material existed, the room existed, the composer
  did not take it.
- **Questions asked:** none yet; the first is whether the next story's own price (head + first run)
  is what refuses it, or the share rule (`room - needed < own_last`).
- **Beyond the ask:** p11 is also the case that would prove the head charge is not merely correct but
  *useful* — a page with 1004px of room can pay a 180px display head twice over.
- **Raw material:** the plan of `harness-local/freeze/image-heavy/material.json` at shape a4;
  `page.opening-declined` on p11, if it exists, carries `needed_px`, `free_px` and `own_last_px`.
- **Method and tools:** print p11's decline record, then the next story's `opening_price` and the
  share rule's own numbers; a falsifier that asserts p11 carries two placements or states why not.
- **Independent proof:** the drawn page, not the plan — the ledger's `page-ledger.mjs` route.
- **Rewritten ask:** make `image-heavy` A4 p11 either carry the next story's opening or say, with the
  four numbers, which rule refuses it.
## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50
## Provenance measured by the audit round at `f0b08556`, parked here for the next pass
The audit names four `region-overflow` findings on `long-read` A4. **p8 is not diagnosable from the
plan** and is parked until the audit's owner lands per-row provenance; the numbers are:
`p8` has **1645 characters** of text in 1 image + 1 heading + 5 paragraphs, at
`grid.characters = 44.7` in 2 columns of 316.82px = **37 column-lines**, which is **19 rows,
427.5px of body**, plus a **65.5px** head; the audit allocated **13 rows (292.5px)** and measured
**663.0px of ink (+370.5)**. Three candidates fit the gap and none is proved: the picture row, the
paragraph gaps (7 x 11.7 = **81.9px**), and the reader's `ceil(estimated / columns)` division.
## The row unit is a global 22.5px and the front draws 24.0px  (p1's 51.2px)
`p1` allocated **34 rows x 22.5 = 765.0** and inked **816.2**; `816.2 / 34 = 24.0px` per allocated
row. The front's body draws at a **24.0px** line, and the plan states **one** leading for the whole
paper (`geometry.line_px` 22.5, from `PageBox.line_h`), never per role. The page row must state its
own **`row_px`**, and the front's six roles differ: this is the same class as `capacity_for` taking a
page number and assuming one unit.
## The dateline is a reserve defect  (p1's 7.6px overlap)
`steps.masthead_rows` returns `round((furniture_front - furniture_reading) / line_px)` = **8 rows
(180.0px)** from 173.1px. The crown draws *masthead, motto and dateline*, and a reading page has no
dateline: the difference of the two reserves cannot contain that extra line, which is why
`The Daily Tea · No. 1` sits **7.6px** into the body's first line. It is short by the dateline's own
line (~14.5px at this measure), not by a rounding. Falsifier: no element of the crown shares a row
with the body's first line, on all four snapshots.
## The 27px is not in the plan (mixed-day A4 p4, p5, p6)
Measured on the composer at `1658a5c9`, `mixed-day` A4 is 8 pages and **none is over its box on
paper**: `reserve_px + used_px / columns - content_h` is `-585.06` (p4), `-647.16` (p5), `-744.81`
(p6). Those three pages are between two and three quarters of a box **empty**. So the round's `+27`
is the **drawn** page and not a reserve shortfall: 27.0 = 22.5 x 1.2 exactly, and **nothing in this
plan is 27.0** (line 22.5, para_gap 11.7, head 95.0, reserve 130.3). Naming it blind would be a tenth
finding. It needs the audit's `first_row` on those three pages, which the owner's round can produce
and the composer cannot.
The one term all three share: `region.head.h_px = 95.0` is **drawn** and the page reserves
`base 130.3 + 0`, because `reading` is not in `HEAD_ALWAYS` (`furniture.reserve` says why: charging
it cost `long-read` its shared page). 95.0 - 45.0 = **50.0 short**, not 27.
## The phone's shared cause: the reserve states two head lines and the region draws four
`mixed-day` phone p1: `reserve_px 389.4`, `regions[0].head.h_px 428.0` — **the page reserves less
than the head it states**, by 38.6px. Same class on every phone reading page: head `95.0` against
`90.2`. `ROLE_HEAD_LINES` is a stated guess ("two lines"), the region's own block is measured, and
`reserve` cannot see the words. The front's title wraps to **four** display lines at a 358px measure.
That is a provable under-charge and it is the `chrome-mismatch` family: drawn furniture is larger
than the reserve that was charged for it. The fix belongs in `reserve` as a floor from the page's own
regions, not as a bigger guess.

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
