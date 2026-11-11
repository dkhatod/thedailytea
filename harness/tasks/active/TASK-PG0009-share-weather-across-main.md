---
id: TASK-PG0009
title: "Share weather across main pages"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "b095e65dc1cc3bc6e99b437958ef677f5a590130"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Use one weather background and control on Home, Archive, Profile, and Sources, including direct entry and client navigation.

## Non-goals

Do not change page content, reader workspaces, weather providers, or saved-location semantics.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** All four main pages share current weather, saved location, and the existing control; page content stays intact.
- **Questions asked:** Owner approved sharing the background and control with those semantics.
- **Beyond the ask:** Preserve one backdrop instance and motion-pause state during navigation so daily readers see one consistent environment. Depth fits; Altitude and Range add scope without improving this routine reuse task.
- **Raw material:** Root layout, Home backdrop, weather context and control, and route surface CSS.
- **Method and tools:** Lift existing presentation into the shared layout, remove conflicting route grounds, and use Svelte analysis and browser regression tests.
- **Independent proof:** Browser tests verify the same background, control, weather state, and pause state across routes and direct entry; full verification checks regressions.
- **Rewritten ask:** Share the existing weather surface and control across Home, Archive, Profile, and Sources without duplicate weather owners or changes to other routes. Pass route-navigation and direct-entry regression tests.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Reuse the layout weather owner and add shared weather-ground CSS; keep route content separate.
2. Remove route-specific opaque grounds and Profile's light masthead override.
3. Add navigation and direct-entry tests, run Svelte analysis and verification. No large module needs expansion or splitting.

## Progress
- 2026-11-09: Owner approved the shared main-page weather behavior.

## Recall
### 2026-11-09T03:05:57+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/routes/+layout.svelte`, `frontend/src/routes/home/+page.svelte`, `frontend/src/routes/home/shared-weather.e2e.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npx playwright test src/routes/home/shared-weather.e2e.ts --workers=2
  result: 10 passed
- kind: command_ran
  command: npm run check
  result: pass; 0 errors and 0 warnings
- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-PG0009 --status READY_FOR_REVIEW --full
  result: failed; backend test setup rejected quoted PostgreSQL URL
- kind: criterion_met
  criterion: All four main routes share weather and its control on direct entry and navigation.
  evidence: frontend/src/routes/home/shared-weather.e2e.ts

## Blockers
- `make verify-full` stopped in backend test setup: the configured PostgreSQL URL contains literal quote characters and Pydantic rejects it. The full gate did not reach frontend or browser tests.

## Terminal Status
- **Current state:** IN_PROGRESS; full verification blocked by the database URL configuration.
- **Next action:** Correct the local test database URL and rerun the full gate.
- **PR:** Not requested.
- **Merge commit:** None.

## Verification

``` bash
make verify-full
```
