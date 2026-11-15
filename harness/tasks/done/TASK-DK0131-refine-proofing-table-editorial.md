---
id: TASK-DK0131
title: "Refine proofing table editorial controls"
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

Give the existing proofing workspace a cohesive editorial control language, covering sections, blocks, source selection, delivery and paper setup.

## Non-goals

Do not change settings semantics, add dependencies, or replace the approved light workspace layout.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Test keyboard focus, responsive sizing, selected states and existing interactions, not only visual uniformity.
- **Raw material:** Existing Svelte workspace, shared controls, product tokens and settings browser tests.
- **Method and tools:** Owner approved editorial tools: fine rules, compact rows, miniature previews and restrained feedback. Review actual component hierarchy, make a cohesive pass, inspect desktop and mobile, and run tests.
- **Independent proof:** Automated interaction and accessibility checks plus visual browser inspection.
- **Rewritten ask:** Unify every workspace component as a family of direct, precise editorial tools while retaining existing behavior.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect component responsibilities, callers and rendered states. SettingsSurface owns form state and several presentation responsibilities; avoid extending that coupling and extract only cohesive UI that can keep a narrow interface.
2. Refine section, block and source controls; align delivery and page setup with the same selection and disclosure grammar.
3. Verify interactions, responsive rendering and the full frontend gate.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-04T21:41:51+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/settings/SettingsSurface.svelte`, `PaperOutline.svelte`, `frontend/src/routes/papers/settings.workspace.e2e.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: cd frontend && npm run check
  result: pass; zero errors and warnings
- kind: command_ran
  command: isolated paper-settings Playwright suite on ports 4273 and 4280
  result: pass; 49 tests, including keyboard source selection and mobile open block
- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-DK0131 --status READY_FOR_REVIEW --full
  result: blocked at Playwright by occupied port 4173; 1118 frontend unit tests passed

## Blockers
- Full gate stopped because port 4173 belongs to an existing process. It was left untouched.

## Terminal Status
- **Current state:** Component pass implemented; full gate blocked.
- **Next action:** Review the result with the owner and rerun full verification when port 4173 is free.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
