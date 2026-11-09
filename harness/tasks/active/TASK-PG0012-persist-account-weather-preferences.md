---
id: TASK-PG0012
title: "Persist account weather preferences"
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

Save a signed-in user's weather location and temperature unit to the database and restore them across devices; fetch fresh weather on return.

## Non-goals

Do not persist forecasts or precise device coordinates; do not change weather providers.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Account settings are location and unit, not stale observations. Fetch weather directly from Open-Meteo as before.
- **Questions asked:** Owner requested database persistence and delegated design choices. Existing local preferences must not be silently uploaded to another account.
- **Beyond the ask:** Protect user isolation, privacy disclosure, asynchronous writes and clearing across devices. Depth applies; Range and Altitude add scope beyond this persistence change.
- **Raw material:** Account API, notebook preference persistence, weather panel, storage and tests, data model and API documentation.
- **Method and tools:** User-scoped repository, authenticated same-origin proxy, schema migration, browser preference owner, independent tests, and ADR.
- **Independent proof:** Two-user isolation and reload tests, browser integration and full verification.
- **Rewritten ask:** Save account weather location and unit securely across devices, disclose server storage, avoid stale forecasts and silent cross-account import, and prove isolation and restoration with tests.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add narrowly scoped weather preferences persistence, authenticated API, migration and schema ADR, following notebook preferences.
2. Add SvelteKit proxy and integrate account preference synchronization with the existing weather controller without implicit cross-account imports.
3. Test authorization, restoration, clear, async ordering and full verification. New modules separate persistence from presentation; avoid expanding monoliths.

## Progress
- 2026-11-09: Owner delegated design decisions. Store preferences only and request fresh conditions.

## Recall
### 2026-11-09T03:51:37+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-09T03:51:37+00:00 schema: none
### 2026-11-09T03:51:37+00:00 api: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/migrations/versions/20261108_0900_0018_weather_prefs.py`
- `backend/tests/test_weather_prefs.py`
- `docs/adr/0062-account-weather-preferences.md` (proposed; human review required)
- `frontend/src/lib/weather/WeatherPanel.svelte`
- `frontend/src/routes/home/weather.e2e.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: Focused PostgreSQL weather endpoint tests with normalized local test URL
  result: 18 passed
- kind: command_ran
  command: Playwright weather, shared weather, and delivery suites with isolated fake API port
  result: 47 passed
- kind: command_ran
  command: npm run check and standalone weather browser check
  result: pass; zero Svelte diagnostics and Chromium and WebKit browser checks passed
- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-PG0012 --status READY_FOR_REVIEW --full
  result: failed because the local test database URL contains literal quotes
- kind: criterion_met
  criterion: Save location and unit per account and restore weather with a fresh forecast.
  evidence: backend/tests/test_weather_prefs.py and frontend/src/routes/home/weather.e2e.ts

## Blockers
- Full verification stops in backend test setup because the configured test database URL contains literal quote characters. The schema ADR is proposed and requires human review.

## Terminal Status
- **Current state:** IN_PROGRESS; full verification blocked.
- **Next action:** Correct test database URL and run full gate; obtain human review of schema ADR.
- **PR:** Not requested.
- **Merge commit:** None.

## Verification

``` bash
make verify-full
```
