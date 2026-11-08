---
id: TASK-DK0191
title: "A page is filled, not assigned"
owner: "Dhruv Khatod"
branch: ""
base: "4fb9574ab96bc8c303e7dce02e12aa938272e0c9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-08"
---

## Goal

Rebuild the `shapes` experiment so a sheet is composed instead of assigned: one
shaped opening, then every following sheet is filled with as many complete units
as its regions hold, briefs sharing a column, and a brief never split. Done means
every page but the paper's last ends within 4 rows of the foot
(`page_fill` reports zero short pages) and the filler becomes a hard check for
this experiment.

## Non-goals

No change to `backend/app/composition`. No new shape beyond the two already in
`SHAPES`. No edition voice, no shaped continuation — those need the ADR in
TASK-DK0192's definition. This task is the workbench's filler only.

## Definition
- **Assumptions and readings:** the owner saw pages A7-A15 and called them badly
  put together. I read that as two defects: the experiment places one item per
  sheet, and a short story was labelled a brief yet still allowed to continue
  (pages A9 and A10 are one-row sheets). A page is a budget to be spent, not a
  slot to be assigned; I chose to build the spending rule rather than special-case
  the empty pages.
- **Questions asked:** Asked two, answered. (1) Should the fill gate be its own
  task? — yes, first. (2) Should the engine's bugs be fixed before the visual
  overhaul? — contract and measurement defects first; the allocator's behaviour is
  replaced rather than repaired.
- **Beyond the ask:** the owner asks for pages that are not empty. A top
  professional would build the *rule* the old allocator never had — a page can
  only end when nothing it owns fits — and prove it on the same corpus, so the
  production stage inherits a tested idea instead of a rewrite from scratch.
- **Raw material:** `scripts/composition_workbench/experiments/shapes.py`, the
  fill report from TASK-DK0190, `backend/app/composition/page_bounds.py`
  (`STRIP_ROWS`, `BRIEF_ROWS_MAX`), and the pages the owner judged.
- **Method and tools:** regions with capacities; fill each region greedily from a
  queue of units; briefs are atomic and share the margin or a band; spill whole
  units to the next sheet; report fill; fail the check when a page ends short.
- **Independent proof:** `page_fill` must report no short page on the committed
  corpus, and the reader must still draw every page without a clipped placement.
- **Rewritten ask:** "Compose each sheet: fill its regions with complete units,
  keep briefs atomic, and prove no page ends more than four rows short."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. A queue of units (story, brief) and regions with capacities.
2. Fill the opening shape, then fill each later sheet, briefs first.
3. Keep a brief atomic: one placement, no parts, never printed alone on a sheet
   when a column has room.
4. Report fill; make `page_fill` a failure for this experiment.
5. Render it in the reader and check for clipping and short pages.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-08T05:19:29+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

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
