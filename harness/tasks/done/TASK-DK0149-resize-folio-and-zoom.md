---
id: TASK-DK0149
title: "Resize folio and zoom paper proof"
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

Match the workspace more closely to the approved study, remove the specified preview copy, add accessible sidebar resizing and proof zoom, and let readers collapse each right-sidebar group.

## Non-goals

Do not change composition, print geometry, saved paper settings, or remove preview errors and empty states.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve real proof geometry, accessible keyboard operation, responsive layouts, and recoverability when browser storage is unavailable.
- **Raw material:** Approved folio study, live components, existing browser tests, and actual browser screenshots.
- **Method and tools:** Compare study and production, implement minimal controls with browser-local view preferences, use focused browser tests and Svelte diagnostics.
- **Independent proof:** Pointer and keyboard tests, persistence tests, responsive browser review, and full gate.
- **Rewritten ask:** Remove the specified copy; replace the two-width folio toggle with a draggable and keyboard-operable desktop divider; add proof zoom out, zoom in, percentage, and fit whole page. Remember both width and zoom on this browser, as owner confirmed. Keep mobile stacked and keep preview errors and empty states. Make each right-sidebar group independently collapsible and initially open, preserving nested block controls.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect mockup and live desk; test current geometry and behavior.
2. Add accessible desktop divider and proof zoom with local persistence; remove the requested copy.
3. Compare live views, run focused tests, Svelte diagnostics, and full verification.

## Progress
- Owner approved desktop draggable divider with keyboard controls, Fit/zoom buttons, mobile stacking, and remembering both view preferences in this browser.
- Owner also requested collapsible right-sidebar groups. Keep them independently operable and initially open.
- Owner requested a text box labelled Max length. The current control is already a numeric text input; retained it and clarified the label.
- Added independent open-by-default folio groups, a pointer/keyboard divider, local persistence, and proof zoom with Fit. Removed the requested preview summary and boilerplate while retaining errors and empty-state messages.
- Focused settings tests: 35 passed; final controls suite: 5 passed; both Svelte autofixers report no issues. Live desktop review exposed a Fit overlap with the save bar, now covered by a regression test and corrected.
- Final code revision: `TDT_WORKERS=3 make verify-full` passed with 451 Playwright tests. The gate delegates Docker boot and OpenAPI drift to CI.

## Recall
### 2026-11-06T19:18:54+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-06T19:18:54+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-06T19:18:54+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-06T19:18:54+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/settings/SettingsSurface.svelte`
- `frontend/src/lib/settings/DrawnPreview.svelte`
- `frontend/src/routes/papers/settings.view-controls.e2e.ts`
- Focused outputs: `/tmp/dk149-focused2.log` and `/tmp/dk149-final-focused.log`
- Full gate output: `/tmp/dk149-full.log`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: TDT_WORKERS=1 npx playwright test src/routes/papers/settings.view-controls.e2e.ts
  result: 5 passed
- kind: gate_passed
  command: TDT_WORKERS=3 make verify-full
  result: pass (451 Playwright tests; Docker boot and OpenAPI drift delegated to CI)

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW; full gate passed on the final code revision.
- **Next action:** Continue broader visual fidelity review in TASK-DK0146; the real proof still differs from the illustrative study.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
