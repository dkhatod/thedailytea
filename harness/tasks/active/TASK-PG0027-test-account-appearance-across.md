---
id: TASK-PG0027
title: "Test account appearance across browser contexts"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "72a8e1e45897d890d68d770342962ac745f3cec7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Test that Night follows an account through a fresh browser and a new login against a real backend.

## Non-goals

Product code and concurrent appearance implementation.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** A disposable real-backend account is required; the configured Playwright API is fake. This is a focused test-only change.
- **Questions asked:** none needed — one reasonable approach.
- **Beyond the ask:** Exclude a false pass from existing Night settings or shared browser storage.
- **Raw material:** ADR-0063, Playwright configuration, login and profile surfaces.
- **Method and tools:** Playwright, two logins, isolated contexts, and an unmocked server.
- **Independent proof:** A passing real-backend browser test with successful Day and Night writes.
- **Rewritten ask:** Test Night persistence after a fresh login without product changes or mocked persistence; report missing infrastructure.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect existing tests and implementation status.
2. Add a real-server opt-in test using a disposable account.
3. Run available checks and record limitations.

## Progress
- 2026-11-09: Added opt-in real-server test and a separate fake-backend cross-context test. The fake test uses injected session cookies and in-memory persistence.
- 2026-11-09: Reproduced combined test failures with the stale fake server on port 4180. Added an isolated Playwright configuration; the combined suite passed twice.

## Recall
### 2026-11-09T18:56:04+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- frontend/tests/account-appearance-real.e2e.ts
- frontend/tests/account-appearance-fake.e2e.ts
- frontend/tests/fake-api.mjs
- frontend/playwright.appearance.config.ts

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npx playwright test tests/account-appearance-real.e2e.ts --list
  result: pass; one test discovered
- kind: file_exists
  path: frontend/tests/account-appearance-real.e2e.ts
- kind: command_ran
  command: FAKE_API_PORT=4597 npx playwright test tests/account-appearance-fake.e2e.ts --workers=1
  result: pass; one test passed
- kind: command_ran
  command: npx playwright test --config playwright.appearance.config.ts tests/account-appearance-fake.e2e.ts src/routes/profile/profile.e2e.ts --workers=1
  result: pass twice; six tests passed each time

## Blockers
- Real-backed server and disposable credentials are needed to execute the real-backend test. The stand-in cannot prove backend authentication or database persistence.

## Terminal Status
- **Current state:** In progress; real persistence remains unverified.
- **Next action:** Run the test against the real server after the appearance implementation lands, then run the full gate.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
