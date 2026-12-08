---
id: TASK-DK0281
title: "Why a page breaks with 680px of room: the paginator's heights against the drawn ones"
owner: "Dhruv Khatod"
branch: ""
base: "7b26246379666395171c688b1211b7f5450a68b5"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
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

**Status at `1bd07a9` — read this first.** §1–§8 below were measured at `df2369d` (plans
`b09bea35e51f` / `0426029d2be6`). They are superseded: DK0285 proved the air is the cut, DK0286
lets a closing run join a page with room, DK0290 settled dispositions. What did **not** change and
is re-verified on today's code (`1bd07a9`, in-process, nothing written): **(i) the stage trace** —
`paginate` fills a sheet, `split_at_boundaries` cuts it, recomputes each piece's `used_px` and keeps
the sheet's reason on the first piece; `fold` added nothing; **(ii) reading order** — block 6 still
prints after blocks 7 and 8 (sheet 2 now `[8, 6]`, block 6 after the tail of 8), i.e. a picture
deferred past material that follows it in the source. Today's run had to fall back to the **estimate
pass**: `build.measured_from_dom` binds no block from the disk DOM (it names plan `f46ee5b8`, code
moved on), so `heights = {}`. A fresh measured baseline needs a DOM drawn at the revision under test.

**Attribution (superseded numbers).** Measured pass (`build.py --measured` + `probe-dom.mjs`): `long-read` A4 plan
`b09bea35e51f`, `image-heavy` A4 plan `0426029d2be6`, DOM `dom-1440.json` (surface `01d7c415e6`),
revision `df2369d`. No artifact rebuilt. Stages: **(a) `paginate`** = the sheet as filled,
**(b) `split_at_boundaries`** = the plan's pages, `used_px` recomputed per piece, the first piece
keeps the sheet's reason and later pieces get `break.segment-start`, **(c) `fold`** = nothing: no
page carries `break.folded` and a `Fitted` trace shows only round (a) and round (b).

**1. Charged vs drawn.** Every printed block is measured (`Item.measured=True`); charged − drawn =
**0.0 px** on all 45 (`long-read`) and 35 (`image-heavy`) blocks. Pictures are sized from the shape
store, not the DOM (block 6: 484.5 both, estimate 352.4). One citation does not re-derive: p2
`needed_px` **34.4** vs DOM cost **41.0** for block 10 (+6.6) — the plan was written from the DOM
that preceded the one on disk. Every other `needed_px` matches (16→230.0, 32→95.0, 38→149.0).

**2. Pages.** `free = content_h − used`, `free−res = capacity − used = content_h − used − reserve`;
`content_h` 880.96; reserve front 303.4, reading 77.1.

| `long-read` | used | free | free−res | break (stage) |
|---|---|---|---|---|
| p1 | 563.4 | 317.6 | 14.2 | paragraph-continued b8 3/2 (a) |
| p2 | 192.6 | 688.4 | 611.3 | capacity next 10 need 34.4 room 4.7 **(a, kept by b)** |
| p3 | 484.5 | 396.5 | 319.4 | segment-start 6 closing **(b)** |
| p4 | 122.0 | 759.0 | 681.9 | segment-start 9 section **(b)** |
| p5 | 590.4 | 290.6 | 213.5 | capacity next 16 need 230.0 room 213.5 (a) |
| p6 | 793.9 | 87.1 | 10.0 | paragraph-continued b22 3/3 (a) |
| p7 | 782.3 | 98.7 | 21.6 | paragraph-continued b24 4/3 (a) |
| p8 | 803.9 | 77.1 | −0.0 | capacity next 32 need 95.0 room 0.0 (a) |
| p9 | 678.0 | 203.0 | 125.9 | capacity next 38 need 149.0 room 125.9 (a) |
| p10 | 462.5 | 418.5 | 341.4 | source-exhausted **(a, kept by b)** |
| p11 | 218.0 | 663.0 | 585.9 | segment-start 46 closing **(b)** |

`image-heavy`: p1 577.6/303.4/−0.0 (capacity b5); p2 800.2/80.8/3.7 (continued b9); p3
803.9/77.1/−0.0; p4 770.8/110.2/33.1; p5 803.9/77.1/−0.0; p6 746.0/135.0/57.9; **p7 177.0/704.0/626.9
(source-exhausted)**. The owner's "318 for p1" is the `free` column; the reserved figure is 14.2.

**3. The p2 contradiction, resolved.** Two stages, two objects, both numbers correct. Stage (a)
filled one sheet `[8, 6, 9]` to `used 799.13` of `803.86` → **room 4.7**, and that citation is what
p2 carries. Stage (b) cut that sheet into three pieces at story boundaries and **recomputed** each
piece's use: p2 `[8]` **192.6**, p3 `[6]` 484.5, p4 `[9]` 122.0. `used_px` is what p2 prints now;
`room 4.7` is the sheet before the cut. No single page ever held 688 px of room and 4.7 px at once.

**4. Causes ranked (long-read, `free−res`).**

| px | pages | cause | smallest fix | banker conceals? |
|---|---|---|---|---|
| 1293.2 | p2 611.3 (b) + p4 681.9 (b) | the **deferred** picture 6 landed between two pieces of one story (`[8]`, `[6]`, `[9]`); the cut made three pages of one sheet | place the deferred picture above the continued tail, or let the same story's next block follow it | yes — reads as pacing |
| 927.3 | p11 585.9 (b) + p10 341.4 (a) | `_story_key` gives a closing run its own key, so the 218 px preserved tail took a sheet off a 680.5 px page | a closing run with no *certain* furniture takes the item's key | yes |
| 319.4 | p3 (b) | the picture alone — consequence of row 1 | none of its own | yes |
| 0 | p5, p9 | genuine capacity breaks: need 230.0 > 213.5, 149.0 > 125.9 | — | no |
| 0 | p1, p6, p7, p8 | 98.3–100% of capacity | — | no |

`image-heavy` p7 (626.9) is row 2 alone.

**5. Pages 4 and 11 are stage-(b) cuts, not "a new section opens a page".** The rule is false: p6
spans sections 2 and 3, p8 spans 3 and 4 — `_story_key` maps every lead section to the lead's key,
so a section boundary never cuts. p4 is piece 3 of sheet `[8, 6, 9]` (grouped `[8]`/`[6]`/`[9]`,
the picture interrupting the story run); p11 is piece 2 of sheet `[38..42, 46..49]`, cut where the
closing run's story key changes at 46.

**6. Page 3 confirmed, both ways.** `geometry`/plan: p3 = block 6, `segment-start at 6, kind
closing`. Deferral: the DOM row for block 6 carries **`deferred_from: 1`** and the picture draws on
`page-3` only; the contract records `pagination.picture-deferred` (front withheld room for the
reader's start). It is a deferred picture *and* a closing-run segment start; either alone leaves it
on p1.

**7. Reading order (correctness, not space).** Source order is 6 (picture) then 7, 8 (the section's
first paragraphs). It prints as p1 `[0..4, 7, 8]` then p3 `[6]` then p4 `[9]`: **the picture is
deferred past material that follows it in the source**, so a reader meets two paragraphs of the
section before the photograph the section follows. Verified from the DOM (`deferred_from: 1`) and
the plan's `pictures` (block 6 on p3 only). This is the deferral rule printing text before a
picture it precedes; it needs an owner ruling, not a measurement.

**8. `by_block` device mapping (DK0282): refuted as the cause of the air.** No air page carries a
device (`long-read` p2/p3/p4/p10/p11, `image-heavy` p7), and p2's break is stage (a)'s capacity break
(799.13/803.86), which `by_block` does not feed. The bug is live where devices are: `long-read` p1–p2
(pull quote repeats block 8) and p7 (figure repeats block 23), so `_text_lines`,
`pagination.short-page`, `pagination.front-short` and the balance predicate read the device's height
there — a separate defect.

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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
