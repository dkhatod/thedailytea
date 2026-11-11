---
id: TASK-PG0016
title: "Restore and refresh device weather"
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

Restore account weather preferences after reload and refresh a device-selected location on return, while manually selected cities remain fixed.

## Non-goals

Do not continuously track location, change weather providers, or share unrounded coordinates.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Automatic location refresh applies only to an explicit device choice; previous unknown choices stay fixed. Existing account preferences need a migrated database.
- **Questions asked:** Owner approved refresh on return/reload, fixed manual cities, and no continuous tracking.
- **Beyond the ask:** Protect cancellation, failure fallback, accurate privacy messaging, user isolation, and legacy preferences; Depth fits while wider scope is excluded.
- **Raw material:** Real local database migration revision, account API and weather controller, existing browser and database tests.
- **Method and tools:** Persist explicit location source using scoped existing layers and migration; test refresh, denial, reload, stale responses and DB isolation.
- **Independent proof:** Backend database and browser integration regression tests prove storage and refresh behavior.
- **Rewritten ask:** Persist weather mode and preferences, refresh device location on return without tracking, preserve manual and legacy selections, and prove reload and failure paths.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Trace missing preferences and persist an explicit weather location mode in a new migration with user-scoped API.
2. Restore device mode, refresh on reload with a safe saved-location fallback, and keep manual selections fixed.
3. Test migration and account isolation, browser reload and stale callbacks, regenerate artifacts and run full gate. Keep the existing persistence and UI modules cohesive.

## Progress
- 2026-11-09: Owner approved refresh on return/reload. Local configured DB is at revision 16 and lacks the weather table introduced by revision 18; running service connection has not been verified.

## Recall
### 2026-11-09T04:31:49+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-09T04:31:49+00:00 schema: none
### 2026-11-09T04:31:49+00:00 api: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/weather/WeatherPanel.svelte` and `frontend/src/lib/weather/preferences.ts`.
- `backend/migrations/versions/20261108_1000_0019_weather_mode.py`.
- Owner-accepted decision: `docs/adr/0062-account-weather-preferences.md`.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: Focused frontend unit tests and weather Playwright suite (FAKE_API_PORT=4198)
  result: 17 unit tests and 27 browser tests passed against mocked backend.
- kind: command_ran
  command: npm run check
  result: 0 errors and 0 warnings.
- kind: command_ran
  command: Focused backend weather tests against disposable migrated PostgreSQL
  result: 27 passed; upgrade of a legacy row to revision 19 retained its location and defaulted to manual.
- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-PG0016 --status READY_FOR_REVIEW --full
  result: failed; backend test setup rejects the configured quoted test database URL.
- kind: command_ran
  command: uv run python scripts/migrate.py
  result: configured local database upgraded from revision 16 through 19; subsequent --check confirmed head.
- kind: criterion_met
  criterion: Device and manual weather modes restore after reload and retain safe fallback.
  evidence: frontend/src/routes/home/weather.e2e.ts (mocked API) and backend/tests/test_weather_mode_contract.py (real PostgreSQL). Full-stack browser-to-database validation remains outstanding.

## Blockers
- The configured local database was upgraded from revision 16 to 19; the running API's startup-time database target is not independently confirmed.
- Full-stack browser-to-real-database validation has not been run.
- Full verification stopped because the local test database URL contains literal quote characters.

## Terminal Status
- **Current state:** IN_PROGRESS; full verification blocked by test database URL. Owner accepted ADR and backend contract is implemented.
- **Next action:** Correct the test database URL, rerun full gate, and verify authenticated browser-to-database persistence.
- **PR:** Not requested.
- **Merge commit:** None.

## Verification

``` bash
make verify-full
```
