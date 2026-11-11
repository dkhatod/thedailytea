---
id: TASK-PG0031
title: "Fix visitor preference response cleanup"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "72a8e1e45897d890d68d770342962ac745f3cec7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-10"
updated: "2026-11-10"
---

## Goal

Restore network idle for an unauthenticated notebook visitor without changing the login redirect.

## Non-goals

No configuration, database, or unrelated night-mode changes.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Fix only the night-mode work that causes the visitor timeout; preserve login and preferences behavior.
- **Questions asked:** None needed — the user specified the conditional fix and scope.
- **Beyond the ask:** Isolate both contributing requests rather than masking the wait.
- **Raw material:** Failing Playwright visitor test, network trace, and response-body intervention.
- **Method and tools:** Compare browser requests and consume error bodies in the affected fetch paths.
- **Independent proof:** The original visitor test and focused unit tests pass.
- **Rewritten ask:** Diagnose the visitor timeout with minimal traces, fix the proven night-mode cause only, and verify the original test without config or database changes. This is routine because the failure and fix are narrowly scoped.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Reproduce and isolate the request behavior.
2. Test and release error response bodies in the two preference reads.
3. Run the original visitor test and focused unit tests.

## Progress
- 2026-11-10: Both 401 response bodies remain unread; consuming them in a browser probe restores network idle.

## Recall
### 2026-11-10T18:01:10+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/weather/preferences.ts` and `frontend/src/lib/weather/appearance.ts`
- Focused unit tests and existing notebook visitor test.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npx vitest run src/lib/weather/preferences.test.ts src/lib/weather/appearance.test.ts
  result: pass (37 tests)
- kind: command_ran
  command: npx playwright test tests/notebook/basics.e2e.ts -g 'the notebook asks a visitor' --workers=1 --reporter=line --repeat-each=3 --timeout=10000
  result: pass (3 runs)

## Blockers
- Full verification not run: user requested minimal tests and no database or configuration edits.

## Terminal Status
- **Current state:** Focused fix verified; full gate not run.
- **Next action:** Review and run the full gate when permitted.
- **PR:** None.
- **Merge commit:** None.

## Verification

``` bash
npx vitest run src/lib/weather/preferences.test.ts src/lib/weather/appearance.test.ts
npx playwright test tests/notebook/basics.e2e.ts -g 'the notebook asks a visitor' --workers=1 --reporter=line --repeat-each=3 --timeout=10000
```
