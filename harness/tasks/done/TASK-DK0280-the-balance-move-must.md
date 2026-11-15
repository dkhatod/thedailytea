---
id: TASK-DK0280
title: "The balance move must keep every page's records"
owner: "Dhruv Khatod"
branch: ""
base: "3c245958775c1f20759a48b26b311e25b34988a4"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A page that a balance move rebuilds keeps everything it had: its pictures, its repeats, and the source block each repeat
repeats. No page's height charge names material the page no longer states.

## Non-goals

- Changing what a balance move does (`break.balanced`'s intent is unchanged).
- The banker (`TASK-DK0271`).
- Rebuilding artifacts: this defect fires in none of today's eight plans, so the proof is a test, not a new round.

## Definition

**Reading.** Named by the agent that fixed repeat placement (`7ff1ff5`) and reproduced from the code: `paginate()`'s
`break.balanced` rebuild (`backend/app/composition/intent/pagination.py` ~806–826) constructs `pages[-2]` and
`pages[-1]` with `blocks`, `used_px`, `overflow_px`, `reason` and `shrunk` — and **without `pictures`, `repeats` or
`repeats_from`** — while `used_px` keeps the repeat's charge (`previous.used_px - by_block[moved].height`). So a thin
last page that triggers the balance move on a page carrying a device or a plate silently drops the record and leaves the
height accounting one device too large.

It fires in none of today's eight plans, which is why it is a named defect rather than a red one.

**Assumptions.** (1) Moving a block between two pages must move what belongs to it, or the page must stop claiming the
charge. (2) A balance move is a rewrite of two pages, so it is the same failure class as the split: **a page that is
rebuilt is rebuilt whole.**

**Ambition.** Goal beyond the goal: no construction site in the paginator can produce a page whose records and whose
charge disagree — the class, closed once.

**Rewritten ask.** Rebuild both pages whole (pictures, repeats, sources) in the balance move, add a test where the move
fires on a page carrying a device and a plate, and assert the page states what it is charged for.

**Falsifier.** A page carrying a `pull_quote` and a picture, made the target of a `break.balanced` move: after the move
each page's `repeats`/`repeats_from`/`pictures` are consistent with its `used_px`, the repeat appears exactly once across
the two pages, and a test fails on the pre-fix code.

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

1. Reproduce with a hand-built `Fitted` pair that triggers the balance move.
2. Rebuild both pages whole in that branch, reusing whatever `split_at_boundaries`/`_repeats_for` already own.
3. Assert the charge/record agreement and that the repeat occurs once.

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
