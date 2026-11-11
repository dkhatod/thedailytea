---
id: TASK-PG0028
title: "Fix appearance session identity race"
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

Attribute appearance reads and saves only to the identity in the same response.

## Non-goals

Backend code, configuration, and account preconditions.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** GET and PUT return user_id for the session that handled the request. The cookie alone authenticates writes.
- **Questions asked:** Owner chose cookie-only despite the inability to prevent a pending write reaching a switched session.
- **Beyond the ask:** Avoid incorrect cache attribution and preserve offline and import behavior across races.
- **Raw material:** Appearance owner, proxy, tests, and backend response contract.
- **Method and tools:** Adversarial asynchronous session-switch tests and focused Vitest checks.
- **Independent proof:** Session-switch, cache, and import regression tests pass.
- **Rewritten ask:** Use response-bound identity for appearance without client user IDs; test switches and preserve cache and import behavior.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Coordinate the response contract in the existing task.
2. Bind state and cache to each response identity.
3. Run focused tests and record limitations.

## Progress
- 2026-11-09: Owner approved cookie-only semantics and acknowledged the pending-write limitation.

## Recall
### 2026-11-09T22:29:47+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- frontend/src/lib/weather/appearance.ts and appearance.test.ts
- frontend/src/routes/api/appearance/prefs/server.test.ts
- frontend/tests/fake-api.mjs and account-appearance-fake.e2e.ts
- frontend/src/routes/profile/profile.e2e.ts
- Backend coordination: TASK-PG0029.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npx vitest run src/lib/weather/appearance.test.ts src/routes/api/appearance/prefs/server.test.ts
  result: pass, 30 tests
- kind: command_ran
  command: npm run check
  result: pass, zero errors or warnings
- kind: command_ran
  command: npx playwright test --config playwright.appearance.config.ts tests/account-appearance-fake.e2e.ts src/routes/profile/profile.e2e.ts --workers=1
  result: pass, six tests
- kind: command_ran
  command: make verify-full
  result: failed in backend setup due to quoted test database URL; before final test-only additions.

## Blockers
- Full gate needs a valid migrated disposable PostgreSQL test database.
- Backend response contract is coordinated in TASK-PG0029 and needs integration verification.
- Cookie-only writes cannot prevent a pending selection reaching a newly switched session.

## Terminal Status
- **Current state:** Frontend implementation and focused tests complete; full gate blocked.
- **Next action:** Verify with the real backend and run the full gate with a valid database.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
