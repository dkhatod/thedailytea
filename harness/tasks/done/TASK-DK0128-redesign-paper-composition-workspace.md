---
id: TASK-DK0128
title: "Redesign paper composition workspace"
owner: "Dhruv Khatod"
branch: ""
base: "566c4dff8c68b4677625ee604516b15aaf35108b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-04"
updated: "2026-11-04"
---

## Goal

Redesign the real paper settings as a compact newspaper composition workspace, retaining existing settings and save behavior.

## Non-goals

Do not change backend schemas, composition semantics, or unrelated source management.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Make hierarchy, preview, and controls convey composition without redundant explanatory copy; retain accessibility and existing behavior.
- **Raw material:** Existing SettingsSurface, paper layout and schedule types, notebook navigation, and approved owner design discussions.
- **Method and tools:** Evolve existing Svelte surface and styles with a compact header, schedule and paper setup access, and warm instrument-like materials.
- **Independent proof:** Focused tests, Svelte diagnostics, and full frontend verification including responsive browser tests.
- **Rewritten ask:** Replace the real paper settings UI with an Ink & Brass composing workspace, keeping all existing capabilities and save semantics.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Review callers, existing surface and tests.
2. Implement focused workspace and test behavior without changing settings contracts.
3. Verify responsive and keyboard interaction, run final gate, and record evidence.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-04T20:41:33+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/settings/SettingsSurface.svelte`, `PaperOutline.svelte`, and the paper settings page.
- `frontend/src/routes/papers/settings.workspace.e2e.ts`.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: cd frontend && npm run check
  result: pass; zero errors and warnings
- kind: command_ran
  command: make verify-fast
  result: pass on the latest code revision
- kind: command_ran
  command: paper-settings Playwright suite using temporary test copies on ports 4273 and 4280
  result: 49 passed on the latest code revision
- kind: command_ran
  command: cd frontend && npm run test:unit -- --run
  result: 1117 passed
- kind: file_exists
  path: frontend/src/routes/papers/settings.workspace.e2e.ts

## Blockers
- Full verification cannot start Playwright because port 4173 is occupied by an existing process. Do not stop it without owner approval.

## Terminal Status
- **Current state:** Blocked on the full gate. The updated workspace passed verify-fast, 1117 frontend unit tests, and 49 isolated paper-settings browser tests. The normal Playwright server cannot start while port 4173 is occupied.
- **Next action:** Once the port is available, run the full gate and address any browser-test failures.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
