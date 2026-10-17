---
id: TASK-DK0010
title: "Link the reader wordmark to home"
owner: "Dhruv Khatod"
branch: ""
base: "23f9657dd417f9223c4f99da0be92f6891f9a49a"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []
created: "2026-10-14"
updated: "2026-10-14"
---

## Goal

The "The Daily Tea" wordmark in the reader toolbar links to `/home`.

## Non-goals

- The masthead `<h1>` on the first sheet. It shows the paper's own name, and
  stays plain text.
- The running head on each sheet, and the colophon's "Self-hosted" line.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add a failing render test for the wordmark link.
2. Turn the toolbar `<span>` into an `<a href="/home">`.
3. Add the Playwright test. Run `make verify-fast`.

## Progress
- 2026-10-14: The toolbar wordmark was a `<span>`. Made it a link and kept the
  label styling, with an underline on hover.

## Recall
### 2026-10-14T21:46:18+00:00 layout: INBOX
### 2026-10-14T21:46:18+00:00 frontend: INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/layout/EditionPage.svelte`
- `frontend/src/lib/layout/EditionPage.render.test.ts`
- `frontend/src/routes/papers/edition.e2e.ts`

## Claims
- kind: command_ran
  command: npx vitest run --project server
  result: pass (13 files, 142 tests)
- kind: command_ran
  command: npm run check (svelte-check)
  result: pass (0 errors, 0 warnings)
- kind: command_ran
  command: npx playwright test src/routes/papers/edition.e2e.ts
  result: pass ("the reader wordmark links to home")
- kind: criterion_met
  criterion: The reader wordmark links to /home
  evidence: EditionPage.render.test.ts "links the toolbar wordmark to home"
- kind: command_ran
  command: make verify-full
  result: pass (142 frontend unit tests; 35 Playwright tests; backend fast suite)

## Blockers

## Terminal Status
- 2026-10-14: READY_FOR_REVIEW. `make verify-full` passes.
