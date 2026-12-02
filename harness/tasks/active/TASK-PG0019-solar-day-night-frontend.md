---
id: TASK-PG0019
title: "Solar day night frontend plumbing"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "72a8e1e45897d890d68d770342962ac745f3cec7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: "weather"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Expose scheduled solar day/night on the shared body and a preference interface, without changing weather conditions.

## Non-goals

No profile, dashboard, delivery, backend, persistence, or visual redesign.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Auto uses saved weather location when solar data is available, otherwise local clock; preference defaults to auto.
- **Questions asked:** Owner confirmed scope and requested an interface for another agent.
- **Beyond the ask:** Avoid stale state, accidental requests, and changes to weather behavior.
- **Raw material:** Weather provider response, panel lifecycle, shared layout and existing tests.
- **Method and tools:** Validate solar data, schedule transitions, recalculate on visibility, and run focused tests and Svelte checks.
- **Independent proof:** Automated tests cover parsing, transitions, fallback, overrides and lifecycle.
- **Rewritten ask:** Implement frontend-only independent solar time plumbing with an integrable preference interface and verify the behavior.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Extend the existing forecast response without coupling solar validity to weather validity.
2. Connect shared weather state to a scheduled body time and preference interface.
3. Test parsing, lifecycle and integration; run applicable checks.

## Progress
- 2026-11-09: Owner confirmed scope; account persistence and visual styling are handled separately.
- 2026-11-09: Owner extended scope to all routes, reusing the existing saved weather place and tab-session cache without new location permissions.

## Recall
### 2026-11-09T15:19:23+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Frontend weather and shared layout files; no migration.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npm run test:unit -- --run src/lib/weather/weather.test.ts src/lib/weather/solar.test.ts
  result: pass (16 tests)
- kind: command_ran
  command: npm run check
  result: pass
- kind: command_ran
  command: npx playwright test tests/solar-time.e2e.ts --workers=1
  result: pass (1 test)
- kind: command_ran
  command: npm run test:unit -- --run
  result: pass (1209 tests)
- kind: command_ran
  command: node src/lib/weather/browser-check.mjs
  result: pass (Chromium and WebKit)
- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-PG0019 --status READY_FOR_REVIEW --full
  result: fail (backend test setup rejects quoted PostgreSQL URL)
- kind: command_ran
  command: npm run test:unit -- --run src/lib/weather/session.test.ts src/lib/weather/solar.test.ts
  result: pass (5 tests)
- kind: command_ran
  command: npx playwright test tests/solar-time.e2e.ts --workers=1
  result: pass (2 tests; before final cache-clearing adjustment)
- kind: criterion_met
  criterion: Shared body time follows solar transitions independently of weather.
  evidence: frontend/tests/solar-time.e2e.ts

## Blockers
- Full gate stops in backend test setup because the configured PostgreSQL URL has literal quote characters. The backend and configuration are outside this task.

## Terminal Status
- **Current state:** All-page session caching implemented and targeted tests pass; previous full gate was blocked in backend setup.
- **Next action:** Correct the test database URL configuration and rerun the full gate.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
