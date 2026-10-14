---
id: TASK-DK0009
title: "Open past editions in a reader sidebar"
owner: "Dhruv Khatod"
branch: ""
base: "23f9657dd417f9223c4f99da0be92f6891f9a49a"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0006"]
created: "2026-10-14"
updated: "2026-10-14"
---

## Goal

The reader's "Past editions" control opens a sidebar in place. It does not
navigate to another page. The sidebar lists the newest page of editions
(newest first) with a link to each reader URL. When older editions are left
out, the sidebar says so.

## Non-goals

- A separate past-editions page. The `/papers/{paper_id}/editions` index built
  under TASK-DK0007 is removed; the sidebar replaces it. TASK-DK0007's file is
  deleted, not merged.
- Client-side fetching or a JSON endpoint. The list rides the reader load.
- New dependencies.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add failing tests: `EditionPage.render.test.ts` sidebar render tests,
   `editions.test.ts` for `editions`/`hasMore`, and the Playwright test.
2. Extend `EditionPageData` with `editions` and `hasMore`. `findEdition` keeps
   the newest page it already reads and reports whether more exist; `loadEdition`
   returns them. Add `editionLink` to `lib/layout/adapt.ts`.
3. Replace the toolbar link with a `<details>` sidebar. Remove the "All
   editions" footer link. Delete the index route.
4. Update docs and run `make verify-fast`.

## Progress
- 2026-10-14: Reversal of TASK-DK0007 at the user's request. The new design
  reuses the list page `findEdition` already reads, so no extra request. Removed
  `listEditions`, `EditionIndexData` and the `/papers/[slug]/editions` route.

## Recall
### 2026-10-14T21:46:18+00:00 layout: INBOX
### 2026-10-14T21:46:18+00:00 frontend: INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/layout/types.ts` (`editions`, `hasMore` on `EditionPageData`)
- `frontend/src/lib/layout/adapt.ts` (`editionLink`)
- `frontend/src/lib/layout/EditionPage.svelte` (the sidebar)
- `frontend/src/lib/layout/Colophon.svelte` (dropped the "All editions" link)
- `frontend/src/lib/server/editions.ts` (removed `listEditions`)
- `docs/layout-and-rendering.md`, `docs/user-flows.md`

## Claims
- kind: command_ran
  command: npx vitest run --project server
  result: pass (13 files, 142 tests)
- kind: command_ran
  command: npm run check (svelte-check)
  result: pass (0 errors, 0 warnings)
- kind: command_ran
  command: npx playwright test
  result: pass (35 tests)
- kind: command_ran
  command: make verify-full
  result: pass (142 frontend unit tests; 35 Playwright tests; backend fast suite)
- kind: criterion_met
  criterion: Past editions open in a sidebar without leaving the reader
  evidence: edition.e2e.ts "opens the past-editions sidebar without leaving the reader"
- kind: criterion_met
  criterion: The index page is gone
  evidence: "grep listEditions/EditionIndexData/All editions returns no matches"

## Blockers

## Terminal Status
- 2026-10-14: READY_FOR_REVIEW. `make verify-full` passes (142 frontend unit
tests, 35 Playwright tests). Supersedes TASK-DK0007 (file deleted).
