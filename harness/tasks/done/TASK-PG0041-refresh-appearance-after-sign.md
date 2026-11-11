---
id: TASK-PG0041
title: "Refresh appearance after sign in"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "d4df25a979f5aaac13ec74bd3e745fa32ef82147"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Restore appearance after client-side sign-in and preserve authenticated session activity.

## Non-goals

Do not alter preference semantics or unrelated authentication behavior.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner approved addressing the review findings before pushing.
- **Questions asked:** The owner chose fixes before the PR rather than a draft with blockers.
- **Beyond the ask:** Cover enhanced sign-in and session idle expiry with consumer-visible checks.
- **Raw material:** Appearance provider, enhanced login, auth dependencies, and browser tests.
- **Method and tools:** Trace navigation and session refresh, use existing authentication ownership and targeted regression checks.
- **Independent proof:** Real login and preference activity tests pass; full gate passes.
- **Rewritten ask:** Make saved appearance load after client-side sign-in and treat preference requests as session activity.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Confirm the enhanced sign-in and session-activity paths; classes at risk: stale record.
2. Fix refresh and authenticated activity at their existing ownership boundaries.
3. Verify real and fake account flows plus the full gate.

## Progress
- Refresh appearance after client-side navigation, reject stale refreshes during session changes, and use the activity-touching auth dependency.
- Real-backend login passed with a disposable local test account, which was removed after the check.

## Recall
### 2026-11-11T18:28:32+00:00 auth: INBOX, INBOX
### 2026-11-11T18:28:32+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/weather/AppearanceProvider.svelte`
- `backend/app/api/v1/appearance_prefs.py`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Appearance follows enhanced login using a real backend | `npx playwright test --config playwright.appearance.config.ts tests/account-appearance-real.e2e.ts --workers=1 --reporter=dot` with a disposable local test account | 1 passed | Does not exercise the deployed cloud environment. |
| Preference API and client race checks pass | `uv run pytest backend/tests/test_weather_mode_contract.py backend/tests/test_weather_prefs.py backend/tests/test_appearance_contract.py backend/tests/test_appearance_prefs.py -q` and `npx vitest run src/lib/weather/appearance.test.ts` within the grouped run | 48 grouped backend and 68 grouped frontend tests passed | Counts include weather cases. |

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
- none

## Terminal Status
- **Current state:** Enhanced sign-in, real-backend login and full gate passed.
- **Next action:** Review the PR.
- **PR:** https://github.com/dkhatod/thedailytea/pull/103
- **Merge commit:** none

## Verification

`make verify-full` passed on commit `0597a02` with 575 browser tests passed and one skipped. The real-backend login test passed separately with a disposable local account.
