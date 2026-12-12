---
id: TASK-DK0599
title: "Make beat demo output repository relative"
owner: "Dhruv Khatod"
branch: "docs/product-architecture"
base: "45b6dccd8c5e4a5b8cd72f89ec0f48e4000c4566"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "tooling"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-12"
updated: "2026-12-12"
---

## Goal

Resolve the existing beat fixture path from the repository root.

## Non-goals

Do not change fixture contents or composition. This is a routine portability fix.

## Definition
- **Assumptions and readings:** Do not change fixture contents or composition. This is a routine portability fix.
- **Questions asked:** None needed. Keep the existing output location within this checkout.
- **Beyond the ask:** The demo can target a different checkout even when its output name looks right.
- **Raw material:** The scrub finding and backend/_beat_demo.py.
- **Method and tools:** Check scrub and compare the resolved output path in a separate checkout.
- **Independent proof:** Check scrub and compare the resolved output path in a separate checkout.
- **Rewritten ask:** Resolve the existing beat fixture path from the repository root.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** Resolve the existing beat fixture path from the repository root.
- **Plausible failure:** The demo can target a different checkout even when its output name looks right.
- **Falsifier:** Check scrub and compare the resolved output path in a separate checkout.

## Plan
1. Confirm the failure on the base.
2. Change only the responsible boundary.
3. Check scrub and compare the resolved output path in a separate checkout.

## Progress
- 2026-12-12: Isolated the change from unrelated work in the original checkout.

## Recall
### 2026-12-12T18:48:50+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/_beat_demo.py`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The fixture path is portable. | `uv run harness/bin/harness.py scrub` and a path assertion in a second checkout | 1 finding before, 0 after; target matched | No new fixture rendered. |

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
- **Current state:** Path assertion, Ruff and scrub passed.
- **Next action:** Verify with the full fast gate.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
