---
id: TASK-PG0038
title: "Resolve browser verification failures"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "e8d9b9f361fafb7934984555ee35b54857c3bdba"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Resolve the recorded browser verification blockers and run the full gate; explain the workspace file indicators.

## Non-goals

Do not discard unrelated untracked work or change the intended night design without evidence.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The user approved diagnosing the recorded night-scene and native source-settings failures, then running the full gate.
- **Questions asked:** None needed; the user approved the recommended plan.
- **Beyond the ask:** Preserve real user behavior and distinguish obsolete experiments from real regressions.
- **Raw material:** Playwright failure output, existing browser tests, current UI and Git file states.
- **Method and tools:** Inspect failure evidence, diagnose each root cause, use focused browser tests and then the full gate.
- **Independent proof:** The relevant Playwright tests and full verification gate pass.
- **Rewritten ask:** Fix the recorded browser gate failures without hiding real regressions, then verify the complete gate and explain red folder indicators.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Identify the recorded failures and workspace file states.
2. Fix independently established root causes; classes at risk: stale record and silent omission.
3. Run focused browser checks, the full gate and checkpoint commits.

## Progress
- The native source-settings checkbox was blocked by the page stacking order. Raised the dialog and veil above it; both native fallback browser tests pass.
- Current night artwork exists. Earlier experimental tests contain outdated markup and fixture assumptions.
- The owner chose to let the moon scroll away rather than cover text. Moved it clear of the masthead and made its glow follow page scrolling.
- Updated experimental night fixtures for the current scene; retained composited contrast checks at the top and after scrolling.
- The full gate reached 578 passing browser cases and five outdated weather and navigation assertions. Updated them for shared weather and tab-local forecast reuse; focused checks passed.

## Recall
### 2026-11-11T17:39:34+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/settings/SettingsPopup.svelte`
- `frontend/src/lib/weather/NightSky.svelte`
- `frontend/src/routes/home/moon-glow.e2e.ts`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Native source settings save with JavaScript disabled | `cd frontend && npx playwright test src/routes/sources/settings.e2e.ts --grep 'native form fallback' --workers=1 --reporter=line` | 2 passed | Does not cover every plugin schema or browser engine. |
| Moon and glow leave readable text as the page scrolls | `cd frontend && npx playwright test src/routes/home/moon-glow.e2e.ts --workers=4 --reporter=dot` | 19 passed; desktop browser screenshot and moon position checked before and after scrolling | Contrast sampling covers the test fixtures and Chromium only. |
| Weather failures and preferences work with the forecast cache | Focused Playwright run for the five previously failing cases, followed by `npx playwright test src/routes/home/weather.e2e.ts --grep 'temperature preference persists' --workers=1 --reporter=dot` | Four passed in the first run; the fifth passed after its remaining stale count was corrected | Does not cover other weather providers or browsers. |
| The full verification gate passes | `make verify-full` | Passed, including 583 browser tests; one browser test skipped | Docker boot and OpenAPI drift run in CI, not this Makefile target. |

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
- **Current state:** Fixes committed; full gate passed.
- **Next action:** Review checkpoint commits and the unrelated untracked files.
- **PR:** https://github.com/dkhatod/thedailytea/pull/103
- **Merge commit:** none

## Verification

`make verify-full` passed on the final code revision. The browser stage had 583 passes and one skip. Docker boot is not part of this Makefile target.
