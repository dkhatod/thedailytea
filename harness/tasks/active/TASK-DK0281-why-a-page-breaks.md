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

A page cannot have 688px free and 4.7px of room at the same time. Either `used_px` and the break were taken under
different heights, or one of them is not the quantity it claims. Pages 6–8 are 99% full, so the paginator does fill when
its heights agree with the drawing — the air is concentrated where they do not.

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
- <PR URL, migration files, ADR links>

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
