---
id: TASK-DK0341
title: "a page may hold more than one item"
owner: "Dhruv Khatod"
branch: ""
base: "9f8b02c35a8139485a198d27ef0ab11baf2b7ecd"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

**A page may hold more than one item.** Today it cannot, and that single invariant is why the paper reads as *"a copy-paste of
articles with better filters"*: fifteen pages, three items, **zero pages holding more than one thing**.

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** `TASK-DK0330` named the hole and priced it, then stopped at the model:

> *"A page's `ranges` index **one item's body** (`Page.item`, and `contract.py` refuses a range against another item's body), so
> 'the next story's head + N lines on this page' is **a page of two items** — a model change in `contract.py`/`ledger.py`/`heads.py`,
> plus the surfaces."*

And the numbers that make it urgent, from \`9f8b02c3\` on \`long-read\` A4:

| page | used | free (column-px) | next opening priced | the page did not take it |
|---|---|---|---|---|
| 6 | 1064.3 of 1501.3 | **437.0** (218.5 of sheet) | **135.0** | yes |
| 13 | 1204.7 | **296.6** (148.3) | 135.0 | yes |

**Plus the monotony record**: \`review.monotone {shape: [2, 12], pages: [2…15]}\` — **thirteen consecutive two-column pages**.

**Assumptions.** (1) A page becomes a **list of placements**, each naming its own item and its own ranges — the model change the
task is about. (2) A story that starts on a page it shares still **opens** properly: its head, its deck, its byline and at least
N lines, or it does not start there. (3) Every invariant that reads "the page's item" becomes "the page's items": the ledger's
reading order, the heads' per-piece identity, the fold's re-join, the door's held accounting, the reader's adapter. (4) The page
still ends on an edge; a second item never pushes a page over its box — the refusal already exists.

**Rewritten ask.** A page carries one or more placements; a finished story's page takes the next story's opening when the room
holds its price; the plan states each placement's item, ranges and role, and every consumer that assumed one item per page is
changed with it. Nothing is re-derived to hide the model change.

**Owner and reviewer ruling (2026-11-11), which sharpens this task: breadth is earned on the showcase pages, never a quota.**
A page **may** hold more than one item; the edition **chooses** where. The edition moves in three movements — **showcase →
deeper → close**:

1. the **showcase** pages (the opening and the early pages) carry a lead, something else, and a reason to turn;
2. the **deep** pages may carry nothing but the article, and that is not a failure — the measure is comfortable, the
   continuation is unmistakable, headings and images appear where the material earns them, the page ends cleanly;
3. the **close** says what was held or is elsewhere, without pretending a link is an included article.

The failure this task removes is **a page that is the next chunk of text with no attention to hierarchy, continuity, or space** —
not a quiet page. So the falsifier is not "a third of pages hold two things"; it is **the showcase pages carry breadth and the
deep pages are intentional**, and the plan can say which page is which.

**Ambition.** Goal beyond the goal: **the paper stops being a reprint.** A page with a lead and the next story's opening is the
difference between a chapter and a page, and it is the single cheapest change to how the paper *feels*.

**Falsifiers.**

1. **Page 6 takes the opening**: its free 437.0 column-px carries the next story's head + ≥N lines (priced at 135.0), and the
   placement names both items.
2. **Page 13 either takes it or says why**: with 296.6 free and a 135.0 opening, taking it is preferred; refusing it must name
   the share rule that prevented it.
3. **Every consumer survives**: the ledger's reading order, the heads' identity check, the fold's re-join and the doors all pass on
   a page with two items — the sweep over all eight shapes, not one fixture.
4. **No page over its box**, `overflow_px == 0` everywhere, and the monotony count falls: \`long-read\` A4 must not have thirteen
   consecutive pages of the same shape, and the record says the new number.
5. **Mutation**: remove the second placement and falsifier 1 reddens; leave a consumer reading "the page's item" and its test
   reddens.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan

1. Read `contract.Page`, `ranges`, the refusal in `check_contract`, and every reader of `page.item` — the graph is the job.
2. Model: a page holds placements; each names item, ranges, role.
3. Change the consumers one at a time, each with its test, in this order: contract → ledger → heads → fold → doors → reader adapter.
4. Prove the two pages, then the sweep, then the monotony number.
5. This is a slice, not a turn: report at the model boundary before changing consumers.

## Progress
- turn A (`e9f3d093`, `2632f55b`): the page states its placements (one, byte-identical) and the
  ledger walks them. Six one-item digests unchanged.
- turn D: the share rule prices **the part that prints** (`opening.part_px`, basis stated in the
  record: `picture-drawn` / `paragraph-tail` / `whole`). Measured, and it corrects turn C's
  diagnosis: page 13's last block is not a continued paragraph — it is a **plate drawn at 352.4px**,
  so 296.6 − 135.0 = 161.6 < 352.4 and the refusal stands, at the part's price. The phantom charge
  was real for a continued paragraph and is gone; image-heavy also takes openings (pages 5, 6, 11),
  which turn C's measurement missed because it read the record after it became a page field.
- turn C: the sheet's movement (`showcase|deeper|quiet|close`), `head_px`/`masthead_rows` on every
  page row, and the producer's opening is now a **prefix** of the story's first run (priced by the
  head and four lines) instead of the whole run. `long-read` A4: 3 showcase, 12 deeper, 1 close;
  page 6 carries item-09's opening, pages 7 and 13 state `no-opening-to-carry` (a picture opens the
  story / the room would not pay the opening and page 13's own last block, 352.4px). One refusal
  survives on this day. `head_px` 45.0; `masthead_rows` 8 on the front, 0 on a reading page.
  **`review.monotone` does not fall**: `{shape: [2, 12], pages: [2..15]}` — fourteen consecutive
  two-column pages, because a movement is about the placement count and monotony is about the
  **grid**, which the producer does not change.
- turn B: the owner key moved to `(item, block)`, and the producer landed.
  - **2a, the owner key, is a no-op and the six digests say so**: 5a5a6338 (`long-read` a4),
    bc3219db (phone), b4006aea (`image-heavy` a4), 86aa8f08 (phone), 3045b05b (`sparse` a4),
    1ee4b414 (phone) — identical before and after both commits, and identical to `_goldens.ONE_ITEM`.
  - **2b, the producer**: `long-read` A4 page 6 ends 437.0px short and takes item-09's head and
    opening (`used_px` 135.9, free 437.0 -> 301.1); page 13 (296.6 free) still refuses, with
    `needed_px`/`room_px`/`free_px`/`share`/`next_item`. Pages: 16 before, 16 after.
  - **Σ free across the edition: 1464.6 before, 1464.6 after** — conserved, and shown to be
    conserved by construction (`Σ free = Σ capacity - Σ used`; a move keeps `Σ used`). Falsifier 1
    as worded cannot hold; the number that falls is the pages that could not take an opening,
    2 -> 1. Written in `tests/test_composition_shared_page.py` with the arithmetic.
  - Budgets: `contract.py` 1350 -> 1176 (the page/placement model moved to `placements.py`),
    `pagination.py` 1088 -> 1070 (the owner key moved to `placements.py`), `plan.py` 730 -> 676
    (the four-step order moved to `steps.py`). No budget raised.

## Recall
### 2026-11-11T18:33:35+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/composition/intent/placements.py` (new): the page and its placements, `OwnerKey`,
  `owner_rows` — moved out of `contract.py`/`pagination.py`.
- `backend/app/composition/intent/opening.py` (new): the producer, `opening_price`,
  `opening_join`, moved out of `placement.py`.
- `backend/app/composition/intent/steps.py` (new): the four-step order and the monotony runs,
  moved out of `plan.py`.
- `backend/tests/test_composition_shared_page.py` (new): falsifiers 1-6, with the arithmetic of 1.
- `harness-local/questions.md` Q5-Q7: the owner-key footprint, the region the renderer cannot draw
  yet, and falsifier 1's impossibility.

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| The owner key is `(item, block)`, and the six one-item plans did not move | `uv run python /tmp/dk0341/digests.py` -> the six digests | 5a5a6338 / bc3219db / b4006aea / 86aa8f08 / 3045b05b / 1ee4b414, the same before and after both changes and equal to `_goldens.ONE_ITEM` | proves the key change is a move, not that a two-item *page* reads the right row: the two-items fixture has no shared page |
| A page takes the next story's opening when the room pays it | `pytest -k composition` -> `test_composition_shared_page.py::test_one_page_takes_the_next_storys_opening` | page 6 carries two placements (item-00, item-09), 135.9px; 932 composition tests pass | one day (`long-read` A4); `image-heavy` takes none because its stories open on a run longer than the page (the guard that would empty the page) |
| A sheet states its movement, and a showcase that carries nothing says why | `pytest tests/test_composition_shared_page.py` -> `test_a_sheet_states_its_movement`, `test_a_deeper_page_is_not_a_hole` | 3 showcase / 12 deeper / 1 close on `long-read` A4; `no-opening-to-carry` with the day's note on pages 7 and 13; `page.laid-out-short` never on a deeper page (`page.deeper`) | `quiet` has no instance on this day |
| The monotony record falls | `test_the_monotony_record_still_counts_one_shape_and_says_why` | **it does not: `{shape: [2, 12], pages: [2..15]}`, 14 pages**, because monotony counts grid shape and a placement does not change the grid | would need a page to change columns/span, which is a stance or device decision |
| Σ free across the edition falls | `test_air_moved_and_the_number_says_so` | **does not fall: 1464.6 -> 1464.6.** Conserved by arithmetic; the falling number is the pages that could not take an opening, 2 -> 1 | the falsifier as worded is unattainable by any move; only removing a page moves Σ free |
| Both pages state the move, the refusal carries its numbers, both heads name their own item | the same file's falsifier 2-4 tests | `page.opening-shared` (page 6, free_px 437.0, free_after_px 301.1) and `page.opening-handed` (page 7 -> 6, 135.9px); page 13 `page.next-story-refused` with needed_px 135.0, room_px, free_px 296.6, share, next_item item-12; the opening's head names item-09's title | falsifier 5's `showcase`/`deeper` row is turn C; a `deeper` page is still called `page.laid-out-short` |
| No page is over its box, and the refusal still fires | `test_no_page_is_over_its_box_in_eight_shapes` | eight builds, `overflow_px == 0` on every page; a doctored plan raises `OverfullPlan` | eight builds, not the measured round (the owner runs it) |
| Three over-budget files end under budget without a raise | `uv run python scripts/check_sizes.py --quiet` | 0 problems: contract 1176/1331, pagination 1070/1070, plan 676/732 | the move is a move: the six digests cover contract+placement+pagination, not plan |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- `reconciled`/`check_contract` see every placement (contract.py, this commit). What is **not** in
  this commit: `frontend/src/lib/layout/fromPlan.ts:428` resolves each region's block parts against
  `page.item`, so the browser does not draw the `opening` region yet; and the `movement` row
  (`showcase`/`deeper`/`close`, falsifier 5) is turn C.
- Two reds in the tree are not mine: `ruff E501` on `backend/tests/test_composition_overfull.py:66`
  and `backend/tests/test_composition_turn.py:57`, both from commits landed while this ran.

## Terminal Status
- **Current state:** **closed by the owner at `54f7aea7`** (turn D). Four commits: `e9f3d093` +
  `2632f55b` (turn A), `0bcffc9d` (turn B), `68ce1548` (turn C), `54f7aea7` (turn D). Joins:
  `long-read` A4 p6, `image-heavy` A4 p5/p6, `image-heavy` phone p11. Refusals left are all
  **priced**: `long-read` A4 p7 (opens on a picture), p13 (a plate drawn at 352.4 against 161.6 of
  room after the opening), `image-heavy` A4 p8 (112.1 free against a 135.0 price), and each names
  its story.
- **Turn C's state, for the record:** turn B's code is in, gates green for the files it touches: `ruff` (two foreign
  E501s excepted), `pyrefly` 0 errors, `check_sizes` 0 problems, `pytest -k composition` 932 passed.
- **Next action:** none for DK0341. The open dependency is `fromPlan`'s per-region item
  (`d4240bf9`) so the browser draws the opening the plan states; grid monotony belongs to the
  stance (`DK0324`), not to a placement.
- **PR:** not opened (the owner runs the round)
- **Merge commit:** —

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
