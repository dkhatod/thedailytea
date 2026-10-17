---
id: TASK-DK0006
title: "Open the generated first edition from onboarding and home"
owner: "Dhruv Khatod"
branch: ""
base: "23f9657dd417f9223c4f99da0be92f6891f9a49a"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "onboarding"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-PG0001"]
created: "2026-10-14"
updated: "2026-10-14"
---

## Goal

After onboarding generates the first edition, SvelteKit opens that edition in
the reader at `/papers/{profile_id}/editions/{number}`. The home page links its
"Latest edition" row to the same reader path. One helper owns the reader URL
shape.

## Non-goals

- The reader UI itself. It already exists at
  `frontend/src/routes/papers/[slug]/editions/[number]/`.
- The legacy `/edition/[editionId]` redirect stub; it cannot build a reader
  path without an id-to-number lookup.
- Backend onboarding, job, and edition endpoints.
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
1. Add failing tests: `readerPath`/`readerBase` unit test, onboarding loader
   redirect test, home render test.
2. Add `frontend/src/lib/paper/routes.ts` as the single owner of the reader URL,
   and use it in onboarding, home, and `EditionPage`.
3. Align `docs/onboarding.md` §3 and `docs/user-flows.md` with ADR-0010 §6.
4. Run `make verify-fast`.

## Progress
- 2026-10-14: Root cause found. TASK-PG0001 removed the reader and hard-wired
  onboarding success to `/home`; the reader returned later (TASK-DK0005) but no
  entry point pointed at it. Home rendered the latest edition as plain text.
  Wrote failing tests first, then implemented the fix. Docs were still
  describing the removed behavior.

## Recall
### 2026-10-14T21:30:19+00:00 frontend: none
### 2026-10-14T21:30:20+00:00 onboarding: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/paper/routes.ts` (+ `routes.test.ts`)
- `frontend/src/routes/onboarding/+page.server.ts` (+ `load.test.ts`)
- `frontend/src/routes/home/+page.svelte` (+ `render.test.ts`)
- `frontend/src/lib/layout/EditionPage.svelte`
- `docs/onboarding.md`, `docs/user-flows.md`

## Claims
- kind: command_ran
  command: npx vitest run --project server
  result: pass (12 files, 131 tests)
- kind: command_ran
  command: npm run check (svelte-check)
  result: pass (0 errors, 0 warnings)
- kind: command_ran
  command: make verify-fast
  result: pass (398 backend passed, 6 skipped; svelte-check 0 errors)
- kind: command_ran
  command: make verify-full
  result: pass (Playwright 31 passed)
- kind: criterion_met
  criterion: Onboarding opens the generated edition in the reader
  evidence: frontend/src/routes/onboarding/load.test.ts asserts the redirect to /papers/{profile}/editions/{number}
- kind: criterion_met
  criterion: Home links the latest edition to the reader
  evidence: frontend/src/routes/home/render.test.ts asserts the href in the rendered HTML

## Blockers

## Terminal Status
- 2026-10-14: READY_FOR_REVIEW. verify-fast and verify-full both pass.
  docs/ is a `gated` doc trigger; no new ADR because ADR-0010 §6 already
  requires navigation to the generated edition. The doc edits align the
  prose with that accepted decision.
