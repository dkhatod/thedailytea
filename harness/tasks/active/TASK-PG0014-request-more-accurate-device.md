---
id: TASK-PG0014
title: "Request more accurate device weather location"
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

Request high-accuracy device geolocation when the reader selects Use my location; preserve rounded coordinate sharing.

## Non-goals

Do not change weather providers, stored precision, timeout, or manual city search.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Browser location may be approximate; high accuracy is a request, not a guarantee.
- **Questions asked:** Owner approved requesting higher accuracy and preserving rounded coordinates.
- **Beyond the ask:** Verify the actual geolocation options and preserve denial fallback. Depth fits this routine narrow change; wider scope is not needed.
- **Raw material:** WeatherPanel geolocation call and existing browser tests.
- **Method and tools:** Change the browser option and assert it through Playwright with stubbed geolocation.
- **Independent proof:** Browser test verifies high accuracy, fresh request, and denial fallback.
- **Rewritten ask:** Request higher-accuracy device weather location without sharing unrounded coordinates; pass weather browser regression tests.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Update geolocation option without changing permissions or timeout.
2. Assert browser options and rounded coordinates in existing integration tests.
3. Run targeted browser and Svelte checks and full gate. This small edit does not need a module split.

## Progress
- 2026-11-09: Owner approved requesting high accuracy.

## Recall
### 2026-11-09T04:20:42+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/weather/WeatherPanel.svelte`
- `frontend/src/routes/home/weather.e2e.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: FAKE_API_PORT=4193 npx playwright test src/routes/home/weather.e2e.ts --grep 'denied location|device location resolves' --workers=1
  result: 2 passed
- kind: command_ran
  command: npm run check
  result: 0 errors and 0 warnings
- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-PG0014 --status READY_FOR_REVIEW --full
  result: failed because backend setup rejects the quoted database URL
- kind: criterion_met
  criterion: Request high-accuracy browser geolocation and retain rounded coordinates.
  evidence: frontend/src/routes/home/weather.e2e.ts

## Blockers
- Full gate stops in backend setup because the local test database URL contains literal quote characters.

## Terminal Status
- **Current state:** IN_PROGRESS; full verification blocked by local test database URL configuration.
- **Next action:** Correct the URL and rerun full verification.
- **PR:** Not requested.
- **Merge commit:** None.

## Verification

``` bash
make verify-full
```
