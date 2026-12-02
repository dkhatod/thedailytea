---
id: TASK-PG0040
title: "Bind weather writes to sessions"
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

Prevent queued weather writes from crossing account sessions or being reordered across panel remounts.

## Non-goals

Do not change weather settings or expose a new user-facing choice.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner approved fixing review findings before pushing.
- **Questions asked:** The owner chose fixes before the PR rather than a draft with blockers.
- **Beyond the ask:** Avoid stale full-snapshot writes and location disclosure across sessions.
- **Raw material:** Weather writer, API/proxy, existing appearance token contract and account-switch tests.
- **Method and tools:** Bind writes to their session, keep write ordering at a lifetime spanning panel remounts, and exercise session changes and overlapping writes.
- **Independent proof:** Endpoint and browser-facing regression tests reject cross-session writes and preserve latest intent.
- **Rewritten ask:** Protect weather preference writes against account switches and remount races, with no silent retries across identities.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Trace session, writer ownership and current API contract; classes at risk: two authors and stale record.
2. Apply session-bound authorization and durable write ordering with an API decision record. Extract token derivation from request dependencies and panel preference state from the weather UI so each module has one responsibility.
3. Prove account isolation and ordering at consumer surfaces; run the full gate.

## Progress
- Bound weather writes to the active session and ordered them across panel remounts. Added cross-tab and navigation invalidation for stale weather reads.

## Recall
### 2026-11-11T18:28:32+00:00 api: INBOX
### 2026-11-11T18:28:32+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0077-session-bound-weather-writes.md` (draft)
- `backend/app/api/v1/weather_prefs.py`
- `frontend/src/lib/weather/preferences.ts`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Weather writes reject another session and count as activity | `uv run pytest backend/tests/test_weather_mode_contract.py backend/tests/test_weather_prefs.py backend/tests/test_appearance_contract.py backend/tests/test_appearance_prefs.py -q` | 48 passed | Does not cover external clients. |
| Browser preference races and account conflicts are handled | `npx vitest run src/lib/weather/preferences.test.ts src/lib/weather/identity.test.ts src/lib/weather/session.test.ts src/lib/weather/appearance.test.ts src/routes/api/weather/prefs/server.test.ts src/routes/api/appearance/prefs/server.test.ts` and targeted Playwright browser flows | 68 unit and 12 browser cases passed | Cross-tab notifications depend on browser capabilities; visibility and navigation provide fallback. |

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
- **Current state:** Session-bound weather changes and full gate passed.
- **Next action:** Review the PR and draft ADR.
- **PR:** https://github.com/dkhatod/thedailytea/pull/103
- **Merge commit:** none

## Verification

`make verify-full` passed on commit `0597a02` with 575 browser tests passed and one skipped. `make docs-drift` passed before the final test-only and module-split changes.
