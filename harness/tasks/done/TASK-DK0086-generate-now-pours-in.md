---
id: TASK-DK0086
title: "Generate now pours in the same scene"
owner: "Dhruv Khatod"
branch: ""
base: "ebb10cbbd0967a11728d678d285f7769d451c91e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-31"
updated: "2026-10-31"
---

## Goal

"Generate my paper" on the paper controls uses the preparing scene the first
paper uses: the pour follows the worker's source runs over `/sources`, then the
ready sheet holds and opens the edition it built.

## Non-goals

No new endpoint, no migration, no change to the compose queue. `?job=` keeps its
old meaning (a bookmarkable in-flight marker) for every existing consumer,
including the settings popup cases.

## Definition
- **Beyond the ask:** Do not let the pour trap the Back button. The build URL is
  consumed by the pour, so the departure replaces it in history rather than
  pushing, and Back returns to the paper controls, not to a ready sheet that
  immediately navigates forward again.
- **Raw material:** `frontend/src/routes/sources/+page.server.ts` (its load
  already fetches the paper, sources, job and newest edition),
  `frontend/src/routes/+layout.svelte` (the scene renders from `page.data`),
  `frontend/src/lib/onboarding/work.ts` (`sceneFor`), and
  `frontend/src/routes/sources/+page.svelte` (the meta-refresh poll).
- **Method and tools:** One rule for every route that builds an edition
  (`sceneFor`), a `?build=` marker only the Generate action mints, and a client
  poll so the document never reloads under the sheet. TDD: unit tests for
  `sceneFor`, the redirect, then a Playwright case for the pour and for Back.
- **Independent proof:** `src/routes/sources/generate.e2e.ts` — the scene appears
  on the build URL, lands, opens the edition, and Back does not replay it;
  `page.server.test.ts` pins the redirect; `work.test.ts` pins `sceneFor`.
- **Rewritten ask:** When I press Generate, show me the same pour, then open what
  it built.

## Plan
1. `sceneFor` shared by setup and the paper controls.
2. `generate` redirects to `?build=<job>`; the load attaches `reveal` only for
   that marker, so `?job=` stays quiet.
3. The page polls with `invalidateAll` while pouring (no meta-refresh reload
   under the sheet); the departure replaces the build URL in history.

## Progress
- 2026-10-31: Done as above. The meta refresh stays for plain `?job=` so the
  settings popup cases keep their no-JS behaviour and their assertions.

## Artifacts
- `frontend/src/routes/sources/+page.server.ts`, `+page.svelte`,
  `page.server.test.ts`, `frontend/src/routes/sources/generate.e2e.ts`,
  `frontend/src/routes/+layout.svelte`, `frontend/src/lib/onboarding/work.ts`,
  `frontend/src/lib/paper/types.ts`, `frontend/tests/fake-api.mjs` (compose POST
  fixture).

## Claims
- kind: command_ran
  command: cd frontend && npx playwright test src/routes/sources/generate.e2e.ts
  result: pass (2/2)
- kind: command_ran
  command: make verify-fast
  result: pass on the final revision
- kind: criterion_met
  criterion: Generate now uses the same pour
  evidence: the e2e sees `.preparing-scene` on `/sources?build=…`, then the ready
    sheet, then the reader
- kind: criterion_met
  criterion: Back is not trapped
  evidence: after the reader, `goBack()` lands on `/sources` with no sheet

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW
- **Next action:** owner reviews; open a PR on request
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

```bash
make verify-fast
cd frontend && npx playwright test src/routes/sources/generate.e2e.ts
```

## Recall
### 2026-10-31T18:40:13+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
