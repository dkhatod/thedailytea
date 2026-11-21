---
id: TASK-DK0449
title: "Build the edition ledger"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0447", "TASK-DK0448"]        # e.g. ["TASK-041"]
created: "2026-11-21"
updated: "2026-11-21"
---

## Goal

Every printed count and minute reads one `EditionLedger`; a printed item costs its printed minutes and the source length prints as the remainder; room follows design §14.4 (weights, day factor, 60% cap); a critic rule refuses a plan whose printed numbers disagree with the ledger. The judge's number checks pass on every corpus day.

## Non-goals

No back section (DK0455), no layout change beyond the words of the numbers.

## Definition

- **Assumptions and readings:** ADR amendment 10 §1. The scout found `flow/desks.py:73–129` sums full lengths, `editor/modes.py:146–157` costs previews at 2 min, and `_select_desks()` uses equal shares.
- **Questions asked:** The owner chose 'the News desk must represent the time we set'; the unit decision was delegated and is recorded in the ADR.
- **Beyond the ask:** Make disagreement impossible by construction (one source, keyed numbers) instead of fixing each number; print what a desk left ('24 more in More, p. 11').
- **Raw material:** `editor/desk_plan.py`, `editor/modes.py`, `editor/order.py:309–325`, `flow/desks.py`, `flow/furniture/desk_contents.py`, `flow/furniture/words.py`; design §14.4; the live day's plan.
- **Method and tools:** TDD: the judge's number checks are the failing tests. Add ledger keys to printed numbers in the plan contract (schema version rises).
- **Independent proof:** The judge's number-truth checks flip from xfail to pass on all corpus days; the live 60-minute paper's News shows printed minutes within its share.
- **Rewritten ask:** Make one ledger the only source of every printed number, charge items by what prints, apply the §14.4 room rule, and refuse plans whose numbers disagree.

Spec: `docs/adr/0088-amendment-10-the-edited-paper.md`. Plan and order: `harness-local/agent-workflow/r11-edited-paper-plan.md`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** Cover, contents, desk heads, pieces and the end page in the reader and print.
- **Plausible failure:** The plan's numbers agree but the frontend formats a different field.
- **Falsifier:** The judge reads printed text from the rendered plan primitives; a hand-broken ledger value makes the critic refuse.

## Plan

1. Define the ledger and its keys; cost rules for brief, preview, full, notice, watch, listen.
2. Route every printed number through it; replace equal shares with §14.4 room.
3. Add the critic rule; flip the judge checks; amend ADR schema version.

## Progress

- 2026-11-21: Created from the r11 edited-paper plan after the r10 draft review. Not started.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

- `docs/adr/0088-amendment-10-the-edited-paper.md`
- `harness-local/agent-workflow/r11-edited-paper-plan.md`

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
