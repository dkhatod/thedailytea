---
id: TASK-DK0008
title: "Redirect the legacy edition URL to the reader"
owner: "Dhruv Khatod"
branch: ""
base: "23f9657dd417f9223c4f99da0be92f6891f9a49a"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0006", "TASK-DK0007"]
created: "2026-10-14"
updated: "2026-10-14"
---

## Goal

`/edition/{edition_id}` resolves to the canonical reader path
`/papers/{paper_id}/editions/{number}`. A malformed or unknown id is a 404.
The route no longer dead-ends at `/home`.

## Non-goals

- Keeping `/edition/{id}` as its own view. It is a redirect only.
- Changing the reader or the index page.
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
1. Add failing tests: `editionReaderPath` unit tests, a route load test, and
   two Playwright tests. Update the fake API so it mirrors the real detail
   response (`profile_id`, UUID ids).
2. Add `EditionDetailDto.profile_id`, add `editionReaderPath` to
   `lib/server/editions.ts`, and rewrite the route load with a UUID guard.
3. Document the redirect in `docs/user-flows.md` §3a. Run `make verify-fast`.

## Progress
- 2026-10-14: The route only knew it held an edition id, so it could not build
  a reader path and redirected to `/home`. The detail endpoint already returns
  `profile_id` and `number`, so the route can resolve it in one read.

## Recall
### 2026-10-14T21:40:02+00:00 frontend: INBOX
### 2026-10-14T21:40:02+00:00 edition: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/api/editions.ts` (`profile_id` on `EditionDetailDto`)
- `frontend/src/lib/server/editions.ts` (`editionReaderPath`)
- `frontend/src/routes/edition/[editionId]/+page.server.ts` (+ `load.test.ts`)
- `frontend/tests/fake-api.mjs` (detail now mirrors the real response)
- `frontend/src/routes/papers/edition.api.e2e.ts`
- `docs/user-flows.md`

## Claims
- kind: command_ran
  command: npx vitest run --project server
  result: pass (14 files, 145 tests)
- kind: command_ran
  command: npm run check (svelte-check)
  result: pass (0 errors, 0 warnings)
- kind: command_ran
  command: npx playwright test src/routes/papers/edition.api.e2e.ts
  result: pass (11 tests, including the two new ones)
- kind: command_ran
  command: make verify-full
  result: pass (145 frontend unit tests; 34 Playwright tests; backend fast suite)
- kind: criterion_met
  criterion: /edition/{id} opens the reader for that edition
  evidence: edition.api.e2e.ts "the legacy edition URL opens the reader for that edition"
- kind: criterion_met
  criterion: A malformed or unknown id is a 404
  evidence: edition.api.e2e.ts "a malformed edition id is a 404"; edition/[editionId]/load.test.ts

## Blockers

## Terminal Status
- 2026-10-14: READY_FOR_REVIEW. `make verify-full` passes (145 frontend unit
tests, 34 Playwright tests).
