---
id: TASK-DK0082
title: "e2e: a smoke gate in CI, and a nightly full run"
owner: "Dhruv Khatod"
branch: ""
base: "d93752019a342f521154c13dcbc71e652b93f0ce"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-31"
updated: "2026-10-31"
---

## Goal

<One or two sentences. What does "done" mean? Be precise enough that the
final claim can be verified against it.>

## Non-goals

<What this task deliberately does NOT touch.>

## Definition
- **Beyond the ask:** an `@smoke` tag plus a workflow step would leave the
  project with two overlapping definitions of "what CI runs" — the grep and the
  config's unreachable `process.env.CI` ignore branch. The professional version
  makes the ignore branch the *single* definition of CI-eligible, says so in the
  config, the doc and an ADR, and selects smoke by user surface rather than by
  artifact shape.
- **Raw material:** `docs/testing-and-deployment.md` §1 (the promise), §1 of
  `TEST-EFFICIENCY-REPORT.md` (what exists: no e2e in any workflow, 353 tests,
  137 s warm), `.github/workflows/verify.yml` (four jobs, SHA-pinned actions,
  zizmor-linted), `frontend/playwright.config.ts` (`webServer` build cost,
  `testIgnore`), and `npx playwright test --list` output.
- **Method and tools:** `playwright test --grep @smoke` for selection and
  `--list` to prove it; `time npm run test:e2e:smoke` for measured cost; `uvx
  zizmor@1.30.1 .github/workflows` for the new workflow; `make verify-fast`,
  `make verify-full`, `harness check --fail-on-seam`.
- **Independent proof:** `npx playwright test --list --grep @smoke` prints ten
  tests in ten files, one per surface, and `npm run test:e2e:smoke` passes them;
  zizmor reports no findings on the new workflow; the nightly's selector
  (`npm run test:e2e` under `CI=true`) is the config's own list, not a comment.
- **Rewritten ask:** "Give the browser layer a CI presence: one `@smoke` flow
  per surface on every push and PR, the whole CI-eligible suite nightly on
  `main`, the config's `testIgnore` list named as the definition of
  CI-eligible, and `docs/testing-and-deployment.md` §1 describing what now
  exists. Do not change test behaviour beyond moving tags."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Curate the `@smoke` set to one flow per surface: add onboarding (the whole
   journey), notebook (a note survives a reload); drop the second archive tag so
   the archive has one flow.
2. Add the `e2e` job to `verify.yml` (own job, so it does not queue behind
   svelte-check and Vitest).
3. Add `nightly.yml`: schedule + `workflow_dispatch`, running the whole
   CI-eligible suite.
4. Name `testIgnore` as the definition of CI-eligible in the config comment.
5. Update `docs/testing-and-deployment.md` §1 and draft ADR-0034.

## Progress
- 2026-10-31: Report F4 (compact-brief red) is stale — it passes today with a
  one-row tolerance. So step 1 of the plan is a no-op, captured as a lesson.
- 2026-10-31: Realigned one item from the plan above: the config's `CI`
  `testIgnore` branch is not dead code. Once CI launches Playwright it *is* the
  definition of CI-eligible, and the doc already says the reader/gesture/
  geometry suites stay local-only. Keeping it removes the two-filter problem
  instead of creating it, so the branch stays and gets documented.
- 2026-10-31: Smoke set = 10 flows in 10 files (entry, login, onboarding, front
  page, reading an edition, archive, notebook, sources, schedule, account).
  `npx playwright test --list --grep @smoke` lists exactly those; they pass in
  12.2 s warm locally.

## Recall
### 2026-10-31T15:18:42+00:00 ci: RULE-004
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `.github/workflows/verify.yml` — new `e2e` job (the `@smoke` subset).
- `.github/workflows/nightly.yml` — new: the whole CI-eligible suite, nightly
  and on demand.
- `frontend/playwright.config.ts` — `testIgnore` documented as the definition of
  CI-eligible.
- `docs/testing-and-deployment.md` §1 — names both workflows and the smoke
  selection.
- `docs/adr/0034-e2e-smoke-gate-and-nightly.md` — the decision.
- `harness/tests/test_verification_workflow.py` — the CI contract test now
  asserts the split (push runs smoke only, nightly runs the full suite).
- `@smoke` moved on three tests: added to `tests/onboarding.e2e.ts` and
  `tests/notebook/basics.e2e.ts`, removed from the second `archive.e2e.ts` test.

## Claims
- kind: command_ran
  command: make verify-fast
  result: pass (748 passed, 6 skipped; svelte-check 0 errors)
- kind: command_ran
  command: make verify-full
  result: pass (Playwright 358 passed, 2.3m)
- kind: command_ran
  command: make verify-docs
  result: pass (seam gate passed, scrub clean, 102 harness tests)
- kind: command_ran
  command: npx playwright test --list --grep @smoke
  result: pass (10 tests in 10 files, one per surface)
- kind: command_ran
  command: npm run test:e2e:smoke
  result: pass (10 passed in 12.2s, warm preview server)
- kind: command_ran
  command: uvx zizmor@1.30.1 .github/workflows
  result: pass (no findings)
- kind: file_exists
  path: .github/workflows/nightly.yml
- kind: criterion_met
  criterion: One @smoke flow per surface runs on every push and PR.
  evidence: verify.yml `e2e` job runs `npm run test:e2e:smoke`; --list shows the
    ten flows (entry, login, onboarding, front page, reading an edition,
    archive, notebook, sources, schedule, account).
- kind: criterion_met
  criterion: The whole CI-eligible suite runs nightly on main.
  evidence: nightly.yml `on.schedule` (08:17 UTC) + workflow_dispatch run
    `npm run test:e2e` under Actions' CI=true, which applies the config's
    testIgnore list.

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW. Uncommitted; no commit or PR made
  (RULE-004: the owner makes the go/no-go).
- **Next action:** owner reads the diff and decides to commit. Then
  `harness task done` with the PR URL.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
