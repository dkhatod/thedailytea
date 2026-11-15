---
id: TASK-DK0043
title: "A paragraph keeps its footing at a page foot"
owner: "Dhruv Khatod"
branch: ""
base: "178fa06b32fbd97a4b73dc362a5fe6ef3d686e48"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-21"
updated: "2026-10-21"
---

## Goal

Newspaper story columns fill sequentially to the page foot (column 1 to the
bottom, then column 2), matching the composer's sequential line charge, instead
of CSS `column-fill: balance` ending both columns early with an empty bottom
margin. No text is clipped and the measured layout contract is preserved.

## Non-goals

No composer line-budget change, no new page-break algorithm, no change to the
measured run/row contract, no re-measurement of stored editions.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** the user chose Option A (sequential newspaper flow) over a
  tail-margin rule or balanced-aware breaks. The change is a renderer fill-mode
  switch, but it must be verified against the composer's sequential charge so
  the page actually fills to the foot rather than overflowing or clipping.
- **Raw material:** `frontend/src/lib/reader/PlacedSheet.svelte` (two
  `column-count` divs, lines ~307 and ~344, no `column-fill` so CSS defaults to
  `balance`); the composer's sequential line budget in
  `backend/app/composition/layout.py`; the user's screenshot showing balanced
  columns ending high with a large empty bottom margin.
- **Method and tools:** add `column-fill: auto` to the story-body column
  divs; browser-check a recomposed page that previously ended early to confirm
  it now fills to the foot; confirm no clipping/overflow into the next row;
  `make verify-fast`.
- **Independent proof:** a browser render of a previously early-ending page
  shows the first column filled to the bottom and text ending at (not above) the
  charged row with no overflow; `make verify-fast` passes.
- **Rewritten ask:** switch the placed-page story columns from CSS balanced
  fill to sequential (`column-fill: auto`) fill so columns run to the page foot
  and match the composer's charge, without clipping or changing the measured
  contract.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add `column-fill: auto` to both story-body column divs in PlacedSheet.
2. Recompose a page that previously ended early; browser-verify it fills to the foot.
3. Confirm no clipping/overflow into the next grid row.
4. Run verify-fast; screenshot before/after.

## Progress
- <date>: <what happened, what was decided>

## Recall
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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
