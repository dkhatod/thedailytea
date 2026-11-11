---
id: TASK-PG0034
title: "Fix weather solar type errors"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "2e8d48aa7e5fe1f3da7abc96c66514d0cd16b548"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: "foundation"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Fix the reported frontend type errors without claiming that the current weather provider supplies solar data.

## Non-goals

Do not ship or redesign the unfinished solar appearance feature.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The untracked solar modules are unfinished work; preserve them and represent absent provider data accurately.
- **Questions asked:** none needed — the requested type repair has one conservative approach.
- **Beyond the ask:** Ensure missing solar data falls back safely rather than asserting a nonexistent provider field.
- **Raw material:** The reported compiler errors, weather provider and model, untracked modules, and existing tests.
- **Method and tools:** Correct the local types, run the focused tests and frontend check, then run the full gate.
- **Independent proof:** Existing weather tests and compiler pass; the full gate reports its actual result.
- **Rewritten ask:** Fix solar and session type errors without fabricating provider data, then verify the frontend and full gate.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Compare the unfinished modules with the current weather provider.
2. Model solar data as optional and test the missing-data behavior.
3. Run the frontend check and full verification gate.

## Progress
- The current provider omits solar data. The draft session now models it as optional and sends null when unavailable.

## Recall
### 2026-11-11T04:57:39+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Solar and session draft modules and their focused tests in `frontend/src/lib/weather/`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Frontend type errors are resolved | `npm run check` in frontend | 0 errors, 0 warnings | Does not integrate the unfinished solar feature. |
| Solar session handles absent provider data | `npm run test:unit -- --run src/lib/weather/session.test.ts src/lib/weather/solar.test.ts` | 6 passed | Does not cover live provider solar data. |
| Full gate reached size check | `make verify-full` | Ruff, Pyrefly, import-linter passed; size check failed | Later full gate stages did not run. |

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
- The full gate stops at existing size budgets for backend/app/main.py, frontend/src/lib/weather/WeatherPanel.svelte, and frontend/src/routes/+layout.svelte.

## Terminal Status
- **Current state:** Reported type errors repaired; full gate blocked by separate size-budget failures.
- **Next action:** Refactor the three over-budget modules, then rerun the full gate.
- **PR:** none
- **Merge commit:** none

## Verification

`npm run check` and six focused Vitest tests passed. `make verify-full` stopped at the size check.
