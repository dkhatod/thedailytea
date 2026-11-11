---
id: TASK-DK0281
title: "Why a page breaks with 680px of room: the paginator's heights against the drawn ones"
owner: "Dhruv Khatod"
branch: ""
base: "7b26246379666395171c688b1211b7f5450a68b5"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Every page break in `long-read` A4 is explained by numbers taken **under one set of heights**, and the edition is
either full or the reason it is not is named. The delta between the height the paginator charged and the height the
browser drew is a measured table, not an inference.

## Non-goals

- Fixing anything. This task produces the measurement and the ranked causes.
- The banker (`TASK-DK0271` is the pacing diagnosis; this is its prerequisite).
- Rebuilding the surface: read the current plans and DOM snapshots.

## Definition

**Reading.** The owner opened the surface and reported large unused space at the foot of most pages, and a page that is
one picture, a running head and air. The plan agrees, and the numbers in it **contradict themselves**:

| page | what it holds | `used_px` | capacity | free by the plan | the break record says |
|---|---|---|---|---|---|
| 1 | blocks 0–5, 7–8 | 563.4 | 881 | 318 | paragraph continued (block 8, 3 lines here) |
| 2 | block 8 (continuation) | 192.6 | 881 | **688** | `break.capacity`: next 10 needs 34.4, **room 4.7** |
| 3 | block 6 (one picture) | 484.5 | 881 | **397** | `break.segment-start` at 6, kind `closing` |
| 4 | block 9 only | 122.0 | 881 | **681** | `break.segment-start` at 9, kind `section` |
| 11 | blocks 46–49 (preserved tail) | 218.0 | 881 | **586** | `break.segment-start` at 46, kind `closing` |

**Units, corrected by review:** two quantities, and both belong in the table — `content_h − used_px` and
`content_h − used_px − reserve_px`. The manager's first table mixed them (318px was the unreserved figure on pages 1–3 and
the reserved one on page 4). `content_h` is 881px; `reserve_px` is per page.

A page cannot have 688px free and 4.7px of room at the same time. Either `used_px` and the break were taken under
different heights, or one of them is not the quantity it claims. Pages 6–8 are 99% full, so the paginator does fill when
its heights agree with the drawing — the air is concentrated where they do not.

**Corrected assumption — do not assume the cause.** The break record and the final page may reflect different stages or an
intervening transformation; the task is to **trace the stages** and name which stage each number was taken in. "Stale
estimated heights" is a hypothesis, not the answer.

**Also false, and corrected:** the manager claimed "every new section always opens a page". Page 6 already spans sections
2 and 3, and page 8 spans 3 and 4 — so pages 4 and 11 need their actual segment-start path traced, not a rule repeated.

**Reading order, not only space:** the wetlands picture is deferred past material that follows it in the source. Verify
and report the order; that is a correctness question independent of the air.

**Assumptions.** (1) The DOM snapshots are the drawing: `dom-1440.json` measures each block. (2) `used_px` is a plan
quantity and the break params are a paginator quantity; the task is to find where they diverge, not to assume which is
right. (3) A conserved explanation exists: ADR-0071's fit pass (measure → rebalance → re-measure) is **not built**, so
estimated heights survive into a measured layout.

**Ambition.** Goal beyond the goal: the edition can answer "why does this page end here" with two numbers that agree —
which is the precondition for any banker, and the reason the reviewer said a banker must not conceal a pagination defect.

**Rewritten ask.** For `long-read` A4 and `image-heavy` A4, build a per-page and per-block table: the height the
paginator charged, the height the browser drew, the delta, and the break reason with its params. Then rank the causes of
air by px and name, for each, the smallest credible fix and whether a banker would only hide it.

**Falsifiers.**

1. Every page whose free space exceeds 15% of capacity has a named cause drawn from the table's numbers.
2. The per-block delta table covers every block on every page, and states which heights were estimated and which
   measured.
3. The p2 contradiction (688px free vs 4.7px room) is explained explicitly, or reported as unexplained with the two
   numbers and the inputs each was taken under.
4. The wetlands page is classified: is it a deferred picture, a closing-run segment start, or both — with the field that
   proves it.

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

1. Read the plan and the bound DOM snapshot for both shapes; build the per-block charged-vs-drawn table.
2. Rank the causes of air by px; write the p2 contradiction down with both inputs.
3. Name the smallest fix per cause, and say which a banker would conceal.

## Progress
- <date>: <what happened, what was decided>

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

**Attribution.** Measured pass, `build.py --measured` + `probe-dom.mjs`: `long-read` A4 plan
`b09bea35e51f`, `image-heavy` A4 plan `0426029d2be6`, DOM `dom-1440.json` (surface `01d7c415e6`).
No artifact was rebuilt. The pre-split pages were recovered by re-running `paginate` in-process on
the same inputs and capturing `split_at_boundaries`' argument (read-only; nothing written).

**1. Charged vs drawn (`long-read` A4).** Every block a page prints is *measured* (`Item.measured
= True`): charged − drawn = **0.0 px for all 45**. Pictures are sized from the image-shape store,
not the DOM (block 6: charged = drawn 484.5, estimate 352.4, −132.1). The 12 blocks absent from the
table are excluded from print. The one citation that does not re-derive from the bound DOM: `p2`
`needed_px` **34.4** for block 10 where the DOM cost is **41.0** (+6.6) — the plan was written from
the DOM that preceded the one on disk; `build.py --check` does not rewrite plans. Every other
`needed_px` matches exactly (16→230.0, 32→95.0, 38→149.0). `image-heavy` A4: same, 35/35 measured,
delta 0.0, no mismatched citation.

**2. Pages, `long-read` A4** (capacity = 880.96 − reserve; reserve reading 77.1, front 303.4):

| p | used | cap | free | break |
|---|---|---|---|---|
| 1 | 563.4 | 577.6 | 14.2 | paragraph-continued b8 3/2 |
| 2 | 192.6 | 803.9 | **611.3** | capacity next 10 need 34.4 room 4.7 |
| 3 | 484.5 | 803.9 | **319.4** | segment-start at 6 closing |
| 4 | 122.0 | 803.9 | **681.9** | segment-start at 9 section |
| 5 | 590.4 | 803.9 | 213.5 | capacity next 16 need 230.0 room 213.5 |
| 6 | 793.9 | 803.9 | 10.0 | paragraph-continued b22 3/3 |
| 7 | 782.3 | 803.9 | 21.6 | paragraph-continued b24 4/3 |
| 8 | 803.9 | 803.9 | 0.0 | capacity next 32 need 95.0 room 0.0 |
| 9 | 678.0 | 803.9 | 125.9 | capacity next 38 need 149.0 room 125.9 |
| 10 | 462.5 | 803.9 | 341.4 | source-exhausted |
| 11 | 218.0 | 803.9 | **585.9** | segment-start at 46 closing |

`image-heavy` A4: p7 free **626.9** (`source-exhausted`, 177.0); p1–p6 free 3.7/0/33.1/0/0/57.9.

**p2 is not self-contradictory: the two numbers are about different objects.** The paginator filled
one page `[8, 6, 9]` to `used 799.13` of `803.86` → room **4.7** (that is the cited number, and it
matches). `split_at_boundaries` then cut it into three pieces at story boundaries and *recomputed*
each piece's use: p2 `[8]` 192.6, p3 `[6]` 484.5, p4 `[9]` 122.0 — the first piece **keeps the
page's reason** while its `used_px` is recomputed for what it now holds. `used_px` = what p2
prints; `room 4.7` = what the unsplit sheet had. Both true, neither about the other.

**3. Causes ranked by free px (long-read A4).**

| px | pages | cause | smallest fix | banker conceals? |
|---|---|---|---|---|
| 1293.2 | p2 611.3 + p4 681.9 | the **deferred** picture 6 landed between two pieces of one story (`[8]`, then `[6]`, then `[9]`), so the cut made three pages of one | place the deferred picture above the continued tail, or let the same story's next block follow it | yes — reads as pacing |
| 927.3 | p11 585.9 + p10 341.4 | `_story_key` gives a closing run its own key, so the 218 px preserved tail took a sheet (pre-page 680.5 of 803.9) | a closing run with no *certain* furniture takes the item's key (P1b already names it) | yes |
| 319.4 | p3 | the picture alone on a sheet — consequence of cause 1 | none of its own | yes |
| 0 | p5, p9 | genuine capacity breaks (need 230 > 213.5; 149 > 125.9) | — | no |
| 0 | p1, p6, p7, p8 | 98.5–100% full | — | no |

`image-heavy` p7 (626.9) is cause 2 alone: the preserved tail is its own page.

**Page 3 is confirmed as both**: a *deferred picture* (`pagination.picture-deferred` on p1; block 6
prints behind the tail by the deferral rule) that is *owned by the closing run* (`segment-start at
6, kind closing`) and so is cut onto its own sheet. **Page 4 is confirmed** as the second piece of
that same cut (`segment-start at 9` because the picture interrupts the group), not a boundary in
the text.

**4. `by_block` device mapping (DK0282): refuted as the cause of the air, live where devices are.**
The air pages carry no device: `long-read` p2/p3/p4/p10/p11 and `image-heavy` p7 have none, and p2's
break is the unsplit page's capacity break (799.13/803.86), which `by_block` does not feed. The bug
does touch `long-read` p1 and p2 (pull quote repeats block 8) and p7 (figure repeats block 23), so
any `_text_lines`, `pagination.short-page`, `pagination.front-short` or balance verdict on those
pages is computed from the device's height — a separate defect, not this air.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| <one sentence a reader would recognise> | `<exact command>` or `path/to/artifact.json` -> `<field>` | <the number or the pass count> | <what this does not cover> |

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
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
