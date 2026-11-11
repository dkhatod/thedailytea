---
id: TASK-PG0035
title: "Add profile day night auto appearance"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "78aea02a3dbcdccbb6214fad039ba12a8f9b0ffd"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Readers choose Auto, Day or Night on Profile. The account choice applies across the app and Auto follows the saved weather location's sunrise and sunset.

## Non-goals

Do not request a new location permission or change weather conditions.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Auto uses the saved weather place; if unavailable, the device clock uses 06:00–18:00 as day.
- **Questions asked:** The owner chose device-local time as fallback and approved account persistence, sunrise/sunset, and immediate transitions.
- **Beyond the ask:** Keep choices scoped to each account and handle stale solar data and save errors.
- **Raw material:** ADR-0063, existing appearance drafts, profile, weather provider, account API, and observed UI.
- **Method and tools:** Reuse existing account and solar components, test user-scoped persistence and boundary transitions, inspect the browser surface.
- **Independent proof:** Account and solar tests and a real browser demonstrate selections, persistence and timed transitions.
- **Rewritten ask:** Add a profile appearance choice that follows the account and sunrise/sunset, with device-clock fallback, and verify behavior end to end.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Integrate accepted account appearance persistence and existing weather solar drafts.
2. Expose the profile control and coordinate appearance and time changes globally. Classes at risk: stale record and boundary off-by-one.
   Extract avatar preparation, reveal lifecycle, weather-panel behavior, and log redaction into focused modules so the touched files meet their recorded size budgets.
3. Verify persistence, sunrise/sunset boundaries, profile UI and the full gate.

## Progress
- Profile selections and a mocked sunset transition were exercised in a browser; account isolation and solar unit tests passed.

## Recall
### 2026-11-11T16:40:15+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-11T16:42:12+00:00 api: INBOX
### 2026-11-11T16:50:04+00:00 schema: INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0063-account-appearance-preference.md`
- `backend/migrations/versions/20261109_1300_0021_appearance_prefs.py`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Profile applies Day, Night and Auto at sunset | Browser session with mocked preference and weather responses | Day and Night changed immediately; Auto changed at the supplied sunset without reload, including mobile inspection | Does not prove real weather provider availability. |
| Appearance preferences are isolated by account | `uv run pytest backend/tests/test_appearance_prefs.py backend/tests/test_appearance_contract.py -q` | 18 passed | Does not exercise a deployed database. |
| Frontend types and focused behavior pass | `npm run check` and `npm run test:unit -- --run src/lib/weather/weather.test.ts src/lib/weather/session.test.ts src/lib/weather/solar.test.ts src/lib/weather/appearance.test.ts src/routes/api/appearance/prefs/server.test.ts src/routes/profile/profile.test.ts` | 0 type errors and 75 tests passed | Does not prove deployed UI. |
| Weather controls retain interactions | `node src/lib/weather/browser-check.mjs` | Chromium and WebKit checks passed | Does not exercise live weather APIs. |
| Profile appearance and automatic solar behavior work in the browser | `npx playwright test src/routes/profile/profile.e2e.ts tests/solar-time.e2e.ts tests/account-appearance-fake.e2e.ts --workers=2` | 9 passed | Uses a fake API and deterministic solar fixtures. |
| Full gate reaches browser tests | `make verify-full` | Backend, lint, size, frontend type and unit stages passed; browser stage reported 488 passed and 96 failed | The run preceded targeted fixes for the appearance and solar cases; the other browser failures remain unresolved. |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- Full browser gate is not green. Many untracked night-scene tests expect moon and delivery artwork not implemented on this branch. The existing native source-settings test still times out without JavaScript.

## Terminal Status
- **Current state:** Appearance feature and focused browser checks pass; full browser gate is blocked.
- **Next action:** Reconcile the separate night-scene experiments and native source-settings fallback before the full gate.
- **PR:** none
- **Merge commit:** none

## Verification

`make verify-full` reached browser tests and failed; focused appearance tests passed after fixes.
