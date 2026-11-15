---
id: TASK-DK0284
title: "A deferred picture prints in reading order"
owner: "Dhruv Khatod"
branch: ""
base: "df2369d8e9b44ea73e72e33a3ef1514a2ca06460"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Every block on a printed page appears after the blocks that precede it in the source. A picture that cannot fit where it
belongs is moved, and the move is recorded, but it never overtakes text that came after it.

## Non-goals

- Whether the picture should shrink, defer, or take a plate (the deferral rule stays).
- The air (`TASK-DK0281`), the banker (`TASK-DK0271`), or the segment-start question.
- Rebuilding: the proof is a plan-level order assertion plus one browser check.

## Definition

**Reading.** Verified on the current plan by the manager, from the plan alone:
`long-read` A4 prints blocks `0–5`, then **`7–8`**, then `6` on a later page. Block 6 is the item's wetlands picture.
So the reader meets the picture **after** two paragraphs that follow it in the source — a reading-order defect, and it is
independent of the air. The deferral itself is legitimate: the picture did not fit on page 1. What is not legitimate is
that the paginator then printed the *following* text and left the picture to overtake it later.

**Assumptions.** (1) Source order is the reading order contract; the reviewer named it and the register's own
`ledger.drawn.order` code exists for a reason. (2) A deferred picture has three honest outcomes — placed at the top of the
next page, placed with the text it belongs to, or recorded as deferred past the end (`picture.deferred`) — and silently
overtaking text is not one. (3) Nothing here changes what a page looks like when order is already correct.

**Ambition.** Goal beyond the goal: no block can be printed out of order without a named reason, which is the same rule
already enforced for repeats and pages.

**Rewritten ask.** Make a deferred picture hold its place in the reading order: if it cannot print where it belongs, it
prints at the next opportunity **before** any later block, or the plan records that it was deferred past them with a code
and the blocks it passed. Assert the order for every snapshot, not only `long-read`.

**Falsifiers.**

1. For every printed plan, the sequence of block indices in page order is non-decreasing, except where a recorded code
   names the pass (assert the exception explicitly rather than allowing it silently).
2. `long-read` A4: the wetlands picture (block 6) prints before block 7, or a code names why it does not.
3. A synthetic page whose picture cannot fit and whose next block is a paragraph: the picture either prints first on the
   next page or is recorded as deferred, and no later block jumps ahead of it.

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

1. Reproduce the order from the plan (blocks 0-5, 7-8, then 6) and write the order assertion as a test.
2. Decide the deferral rule: hold the place, or record the pass with a code — say which and why.
3. Assert on all four snapshots and both shapes; one browser check on long-read A4.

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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
