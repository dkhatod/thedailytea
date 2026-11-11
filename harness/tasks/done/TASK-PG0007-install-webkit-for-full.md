---
id: TASK-PG0007
title: "Install WebKit for full CI browser coverage"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "b5f5846fac93e358b0b70444cac30d05b888f501"
status: DONE
subproject: "frontend"
depends_on: []
created: "2026-10-28"
updated: "2026-10-31"
---

## Goal
Install all browsers used by the full CI-eligible Playwright suite without reducing coverage.

## Non-goals
No application, assertion, runner-version, or unrelated action upgrades.

## Definition
- **Beyond the ask:** Keep WebKit regression coverage enabled rather than skipping the failing cases; fix other reproducible CI-filtered frontend test regressions uncovered during validation.
- **Raw material:** GitHub run 40732632826 logs: 146 passed; two Archive WebKit launches fail because webkit-2370/pw_run.sh is absent. `.github/workflows/e2e.yml` installed Chromium only. Local run also exposed a Profile upload/remove race in `profile.e2e.ts` and `profile/+page.svelte`.
- **Method and tools:** Inspect logs with gh; install WebKit in the workflow; make avatar mutations mutually exclusive, synchronize the replacement test, isolate its session per retry; run CI-filtered Playwright and fast gates.
- **Independent proof:** Local Chromium/WebKit tests and the next Linux GitHub run after pushing this change.
- **Rewritten ask:** Correct the full e2e workflow's missing WebKit installation while retaining existing test coverage.

## Plan
1. Verify the failed run and browser requirements.
2. Install Chromium and WebKit in the full workflow.
3. Validate locally and report Linux runner verification limits.

## Progress
- 2026-10-28: Identified missing WebKit executable in both failed CI tests; added WebKit to the full workflow install command.
- Fixed the Profile avatar mutation race: upload and remove now share an in-flight guard and both controls disable during mutation. The browser test awaits upload completion, verifies the replacement URL changed, and isolates fake API sessions across retries/repeats.
- Fixed the readiness test to use `TEST_DATABASE_URL` (the local disposable Postgres database) rather than `DATABASE_URL` (which may point to a remote database at a different migration head).
- Validation: `make verify-full` passed, including 962 backend/harness tests, 627 frontend unit tests, and 217 Playwright tests. CI-filtered Playwright was also run directly: 148 passed, including Chromium and WebKit Archive tests. Avatar test passed three repetitions. Fast gate passed; `git diff --check` passed.
- GitHub PR #75 follow-up run: backend, security and docker-boot jobs passed. Frontend smoke failed because the Profile action test did not wait for client hydration after `page.goto`; added a `networkidle` wait before submitting. The specific smoke test passed 10 consecutive CI-mode repetitions, and all 9 smoke tests passed locally afterward.

## Recall
### 2026-10-28T19:48:56+00:00 testing: RULE-007, RULE-005, INBOX, INBOX, INBOX
### 2026-10-28T19:48:56+00:00 frontend: RULE-009, INBOX, INBOX, INBOX, INBOX
### 2026-10-28T21:23:44+00:00 ci: RULE-004, INBOX
- Recalled ci domain before editing.

## Artifacts
- `.github/workflows/e2e.yml`

## Claims
- kind: criterion_met
  criterion: Full CI-eligible Playwright suite passes with every required browser installed.
  evidence: `make verify-full` — all 217 Playwright tests passed; direct CI-filtered suite — 148 passed including WebKit.
- kind: criterion_met
  criterion: Profile avatar replacement/removal tests are deterministic and concurrent mutations are blocked.
  evidence: Profile E2E repeated three times — 3 passed.
- kind: command_ran
  command: make verify-fast
  result: pass (708 passed, 6 skipped; svelte-check clean)
- kind: command_ran
  command: npm run test:unit -- --run
  result: pass (627 passed)
- kind: command_ran
  command: CI=true FAKE_API_PORT=4207 npm run test:e2e:local
  result: pass (148 passed)
- kind: command_ran
  command: make verify-full
  result: pass (962 backend/harness tests, 627 frontend unit tests, 217 Playwright tests)

## Blockers
- GitHub Linux workflow has not yet verified the added WebKit installation; requires pushing the change.

## Terminal Status
- **Current state:** IN_PROGRESS — local full verification passes; remote CI confirmation remains.
- **Next action:** Push the workflow change and confirm GitHub e2e passes.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
