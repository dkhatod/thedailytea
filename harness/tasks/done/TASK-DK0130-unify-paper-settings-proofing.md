---
id: TASK-DK0130
title: "Unify paper settings proofing table"
owner: "Dhruv Khatod"
branch: ""
base: "566c4dff8c68b4677625ee604516b15aaf35108b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-04"
updated: "2026-11-04"
---

## Goal

Replace the unfinished dark instrument with the approved light Proofing Table: a cohesive newspaper workspace whose proof, tools, utility panels and controls share a warm, legible visual system.

## Non-goals

Do not alter settings behavior, add dependencies, or replace the existing page layout.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Check focus, contrast, selected, error and responsive states; ensure the proof remains the primary object.
- **Raw material:** Existing workspace and its callers, shared paper tokens, interactive controls and browser tests.
- **Method and tools:** Audit shared surfaces and controls, apply a coherent light visual grammar, inspect actual desktop and mobile states and run the frontend gate.
- **Independent proof:** Component checks, browser interaction tests and full verification.
- **Rewritten ask:** Replace the dark direction with a cohesive, warm and precise light Proofing Table across all workspace tools, retaining settings semantics.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Audit the existing shared controls and surface styles. SettingsSurface mixes form state and presentation; a future split could extract utility panels with typed props without changing form ownership.
2. Apply consistent paper surfaces, type, control, selection and focus treatments.
3. Inspect real desktop and mobile states, run tests and record evidence.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-04T21:30:27+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/settings/SettingsSurface.svelte`, `PaperOutline.svelte`, `LookPicker.svelte`, `SpanPicker.svelte`
- `frontend/src/routes/papers/settings.workspace.e2e.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: cd frontend && npm run check
  result: pass; no Svelte errors or warnings
- kind: command_ran
  command: isolated Playwright paper-settings suite on ports 4273 and 4280
  result: pass; 49 tests
- kind: command_ran
  command: cd frontend && npx vitest run src/lib/settings/design-system.test.ts
  result: pass; 4 tests
- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-DK0130 --status READY_FOR_REVIEW --full
  result: blocked before Playwright by occupied port 4173; 1118 frontend unit tests passed

## Blockers
- Full gate stopped because an existing process occupies port 4173. It was left untouched.

## Terminal Status
- **Current state:** Light visual pass implemented; full gate blocked by port 4173.
- **Next action:** Run the full gate when the port is free; review the workspace with the owner.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
