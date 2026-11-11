---
id: TASK-DK0154
title: "Align paper proof toolbar controls"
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

Place proof zoom on the same row as the Today, Fullest, Sketch, and As printed controls when the space permits. Preserve the existing controls and allow wrapping on narrow screens.

## Non-goals

Do not change preview composition, zoom persistence, or the meaning of the view modes.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Keep controls usable at narrow widths and retain keyboard and screen-reader labels.
- **Raw material:** `SettingsSurface.svelte`, `DrawnPreview.svelte`, and existing proof browser tests.
- **Method and tools:** Render the existing view controls in the preview toolbar with a typed Svelte snippet. Use a wrapping flex layout.
- **Independent proof:** Browser test of vertical alignment and existing zoom and view tests; full frontend gate.
- **Rewritten ask:** Align zoom with the proof modes on wide screens without changing their behavior.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add a browser regression test for alignment.
2. Share the toolbar and retain narrow-screen wrapping.
3. Run the settings suite and the full gate; record results.

## Progress
- 2026-11-06: Recorded the request after starting implementation; the alignment test failed before the toolbar change and passed afterward. This task was created late.
- Browser coverage confirms alignment at 1440px and controls within the viewport at 390px. `npm run check` passed.
- The first full gate failed one schedule test; the serial retry timed out after reporting schedule, preview timing, and onboarding failures. Fixed stale schedule setup, unauthenticated onboarding resets, and preview cache timing.
- A three-worker full gate passed after the fixes: `TDT_WORKERS=3 make verify-full`, including 455 browser tests. The command reports that Docker boot runs in CI.

## Recall
### 2026-11-06T21:53:01+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/settings/DrawnPreview.svelte`
- `frontend/src/lib/settings/SettingsSurface.svelte`
- `frontend/src/routes/papers/settings.fidelity.e2e.ts`
- `frontend/src/routes/papers/settings.e2e.ts`
- `frontend/src/routes/papers/settings.preview.e2e.ts`
- `frontend/tests/onboarding.e2e.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npx playwright test src/routes/papers/settings.fidelity.e2e.ts -g 'proof zoom and view'
  result: pass
- kind: gate_passed
  command: TDT_WORKERS=3 make verify-full
  result: pass; 455 Playwright tests passed, Docker boot reported as CI-only.
- kind: command_ran
  command: cd frontend && TDT_WORKERS=3 npx playwright test src/routes/papers/settings.e2e.ts src/routes/papers/settings.preview.e2e.ts tests/onboarding.e2e.ts --repeat-each=3
  result: pass; 39 tests

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW after the full gate.
- **Next action:** Review the toolbar and independent remaining desk refactor.
- **PR:**
- **Merge commit:**

## Verification

``` bash
TDT_WORKERS=3 make verify-full
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
