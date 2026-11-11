---
id: TASK-DK0147
title: "Resolve paper desk drag test regression"
owner: "Dhruv Khatod"
branch: ""
base: "566c4dff8c68b4677625ee604516b15aaf35108b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-06"
updated: "2026-11-11"
---

## Goal

Fix the drag-reordering browser test regression from the paper desk fidelity pass and verify the complete change.

## Non-goals

Do not alter reorder behavior or remove the compact rail summary.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve accessibility and ensure both menu and drag reorder tests use the actual title.
- **Raw material:** Failed full-gate log, `PaperOutline.svelte`, and `settings.autocomplete.e2e.ts`.
- **Method and tools:** Isolate the title in markup; update test selectors; run Svelte diagnostics and browser tests.
- **Independent proof:** Focused browser test and `TDT_WORKERS=3 make verify-full`.
- **Rewritten ask:** Correct the title lookup regression, retain the visual summary, and rerun the full gate.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Isolate the title and update the affected reorder tests.
2. Run the focused browser tests and Svelte diagnostics.
3. Record evidence and run full verification.

## Progress
- Owner authorized another attempt after TASK-DK0146's full-gate retry failed.
- Isolated the section title from its visual summary and updated both reorder tests. Focused autocomplete/reorder suite: 6 passed; Svelte autofixer reported no issues.
- Final code revision: `TDT_WORKERS=3 make verify-full` passed, including 444 browser tests. Docker boot and OpenAPI drift were not run locally; the gate delegates them to CI.

## Recall
### 2026-11-06T18:31:59+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-06T18:31:59+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-06T18:31:59+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/settings/PaperOutline.svelte`
- `frontend/src/routes/papers/settings.autocomplete.e2e.ts`
- Full gate output: `/tmp/dk147-full.log`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: TDT_WORKERS=1 npx playwright test src/routes/papers/settings.autocomplete.e2e.ts
  result: 6 passed
- kind: gate_passed
  command: TDT_WORKERS=3 make verify-full
  result: pass (444 Playwright tests; Docker boot and OpenAPI drift delegated to CI)

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW; full gate passed on final code revision.
- **Next action:** Review the fidelity pass; remaining visual differences are tracked in TASK-DK0146.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
