---
id: TASK-PG0013
title: "Show device location name in weather"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "2ab83b013c7ec165f3bdc438bd50681039fb5b46"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Show the selected device location's city and region in weather when available, and keep weather functional if lookup fails.

## Non-goals

Do not change the weather provider, account schema or manually searched locations.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** A nearby city and region replace the generic device location label when obtainable.
- **Questions asked:** Owner approved reverse geocoding and the existing label as a failure fallback.
- **Beyond the ask:** Keep forecasts independent of lookup latency; prevent stale results from overwriting a newer selection and disclose the additional provider. Depth fits; this routine change does not need wider scope.
- **Raw material:** Browser geolocation, weather provider, account preference writer and existing browser tests.
- **Method and tools:** Request a reverse geocode with rounded coordinates and timeout; guard cancellation; test success, failure and races.
- **Independent proof:** Unit and browser tests verify display, persistence, fallback and no stale update.
- **Rewritten ask:** Show a device location name without blocking weather or compromising privacy; pass regression tests for success, failure and cancellation.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add isolated reverse geocoding using rounded coordinates and a short deadline.
2. Integrate with existing location lifecycle and account saving, disclose provider.
3. Add targeted unit and browser tests and run frontend and full verification; no module split required.

## Progress
- 2026-11-09: Owner approved a place-name lookup with fallback.

## Recall
### 2026-11-09T04:12:12+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/weather/provider.ts`
- `frontend/src/lib/weather/WeatherPanel.svelte`
- `frontend/src/routes/home/weather.e2e.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: FAKE_API_PORT=4193 npx playwright test src/routes/home/weather.e2e.ts --workers=1
  result: 24 passed
- kind: command_ran
  command: npm run test:unit -- --run src/lib/weather/weather.test.ts src/lib/weather/preferences.test.ts
  result: 15 passed
- kind: command_ran
  command: npm run check
  result: 0 errors and 0 warnings
- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-PG0013 --status READY_FOR_REVIEW --full
  result: failed because backend test setup rejects the quoted database URL
- kind: criterion_met
  criterion: Show device location city and region and retain forecast on lookup failure.
  evidence: frontend/src/routes/home/weather.e2e.ts

## Blockers
- Full gate stops in backend setup because the local test database URL contains literal quote characters.

## Terminal Status
- **Current state:** IN_PROGRESS; full gate blocked by local database URL configuration.
- **Next action:** Correct the test database URL and rerun full verification.
- **PR:** Not requested.
- **Merge commit:** None.

## Verification

``` bash
make verify-full
```
