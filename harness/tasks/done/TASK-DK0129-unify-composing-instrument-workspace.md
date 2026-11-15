---
id: TASK-DK0129
title: "Unify composing instrument workspace"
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

Unify the paper settings workspace as a warm, dark composing instrument around the paper proof, with coherent surfaces, controls, typography, and interaction states.

## Non-goals

Do not change settings semantics, introduce dependencies, or implement the alternative light direction.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Keep selected, focus, error, touch and narrow-screen states as coherent and usable as the default state.
- **Raw material:** Current workspace components, their callers, product tokens, and existing tests.
- **Method and tools:** Audit and align existing components using shared styles and real browser checks; preserve behavior and accessibility.
- **Independent proof:** Component checks, browser tests, and the full frontend verification gate.
- **Rewritten ask:** Develop the approved dark Composing Instrument into a cohesive, precise and cozy workspace where the paper remains the focus and every tool belongs to one system.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Audit existing controls, callers, and product tokens; identify inconsistent surfaces. SettingsSurface owns both composition state and presentation: a future split should extract the delivery and page utility panels with typed props; keep this visual pass scoped to avoid changing form ownership.
2. Unify workspace and control presentation while preserving behavior.
3. Verify responsive, accessible interactions and record evidence.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-04T21:19:17+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/settings/SettingsSurface.svelte`
- `frontend/src/lib/settings/design-system.test.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: cd frontend && npm run check
  result: pass; 0 errors and warnings
- kind: command_ran
  command: isolated Playwright settings suite on ports 4273 and 4280
  result: pass; 44 tests
- kind: command_ran
  command: cd frontend && npx vitest run src/lib/settings/design-system.test.ts
  result: pass; 4 tests
- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-DK0129 --status READY_FOR_REVIEW --full
  result: blocked at Playwright; port 4173 already in use; 1118 frontend unit tests passed

## Blockers
- Full gate stopped because an existing process occupies port 4173. It was left untouched.

## Terminal Status
- **Current state:** Initial instrument pass implemented; full gate blocked and control-by-control visual review remains.
- **Next action:** Review all control, keyboard and mobile states and rerun the full gate when port 4173 is free.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
