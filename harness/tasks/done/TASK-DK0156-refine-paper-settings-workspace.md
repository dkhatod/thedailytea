---
id: TASK-DK0156
title: "Refine paper settings workspace and zoom"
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

Refine paper settings as a contained desktop workspace with a readable zoomable, pannable preview, and a calmer, wider section rail.

## Non-goals

Do not change the paper data model or the newspaper reader's behavior.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Keep overflow reachable on small screens, provide keyboard-accessible controls, and preserve genuine preview error and stale states.
- **Raw material:** Owner feedback, workspace CSS, live preview controller, reader zoom, and existing browser tests.
- **Method and tools:** Inspect interactions and callers; add browser coverage before implementation; reuse existing layout and zoom behavior where appropriate.
- **Independent proof:** Desktop and mobile browser tests, Svelte diagnostics, and full verification.
- **Rewritten ask:** Remove the completed-slow preview sentence; contain desktop panels, retain mobile page scrolling, enable drag-to-pan zoom, move add to the sections heading, soften selected and hover states, widen the rail, and balance disclosure spacing.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect workspace and reader zoom, callers and tests; recall frontend rules.
2. Test and implement the approved responsive workspace and zoom refinements.
3. Verify behavior and record evidence.

## Progress
- Owner approved a heading add button, selected and hover-only rounded backgrounds, and drag-to-pan zoom.
- After visual feedback, aligned the add button, spaced the rows, and removed the opaque wrapper that made the list look rectangular.
- Final full gate passed with 458 Playwright tests; Docker boot and OpenAPI drift are delegated to CI.

## Recall
### 2026-11-06T23:02:15+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/settings/DrawnPreview.svelte`, `PaperOutline.svelte`, `SettingsSurface.svelte`
- `frontend/src/lib/settings/desk/workbar.css`, `folio.css`, and `preview.ts`
- Browser tests: `settings.fidelity.e2e.ts`, `settings.preview.e2e.ts`
- Gate output: `/tmp/dk156-full-final.log`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: gate_passed
  command: TDT_WORKERS=3 make verify-full
  result: pass; 458 Playwright tests; Docker boot and OpenAPI drift delegated to CI
- kind: command_ran
  command: cd frontend && TDT_WORKERS=1 npx playwright test src/routes/papers/settings.fidelity.e2e.ts src/routes/papers/settings.autocomplete.e2e.ts
  result: 20 passed

## Blockers
- none

## Terminal Status
- **Current state:** Full gate passed; ready for review.
- **Next action:** Owner visual review.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
