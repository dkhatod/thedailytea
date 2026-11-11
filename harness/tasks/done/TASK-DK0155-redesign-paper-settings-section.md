---
id: TASK-DK0155
title: "Redesign paper settings section sidebar"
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

Redesign the paper settings sidebar as a quiet table of contents, with no section cards or visible drag handles. Preserve handle-free drag reordering and accessible menu controls.

## Non-goals

Do not change the section data model or the section editor.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve keyboard, touch, reduced-motion, and no-JavaScript access while avoiding accidental drags during section selection.
- **Raw material:** Owner's screenshot and confirmed direction; existing outline, styles, and browser tests.
- **Method and tools:** Inspect the outline and its callers, update browser tests first, then adjust markup and CSS using existing patterns.
- **Independent proof:** Focused browser tests, Svelte diagnostics, and the full verification gate.
- **Rewritten ask:** Use spacious open editorial rows and a margin selection indicator, remove the visible drag handle, allow row dragging, retain menu-based reorder actions, and restore the rule beside the plus button.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect existing outline, callers, styles, and drag tests; recall frontend rules.
2. Test and implement open rows and handle-free reorder without losing accessible actions.
3. Run focused checks and the full gate; record evidence.

## Progress
- Owner confirmed handle-free drag, then requested a rule beside the plus and less cramped rows.
- Added title-based dragging, open rows, more spacing, and a shorter page summary. Focused browser suites: 18 passed.
- First full gate: 454 browser tests passed; one obsolete selected-background assertion failed. Updated that assertion for the approved design.

## Recall
### 2026-11-06T22:41:27+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/settings/PaperOutline.svelte`
- `frontend/src/lib/settings/desk/workbar.css`
- `frontend/src/routes/papers/settings.autocomplete.e2e.ts`
- `frontend/src/routes/papers/settings.fidelity.e2e.ts`
- Gate output: `/tmp/dk155-full-final.log`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: gate_passed
  command: TDT_WORKERS=3 make verify-full
  result: pass; 455 Playwright tests; Docker boot and OpenAPI drift delegated to CI
- kind: command_ran
  command: cd frontend && TDT_WORKERS=1 npx playwright test src/routes/papers/settings.fidelity.e2e.ts src/routes/papers/settings.autocomplete.e2e.ts
  result: 18 passed

## Blockers
- none

## Terminal Status
- **Current state:** Full gate passed; ready for review.
- **Next action:** Review visual result and owner feedback.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
