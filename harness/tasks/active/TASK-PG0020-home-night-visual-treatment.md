---
id: TASK-PG0020
title: "Home night visual treatment"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "72a8e1e45897d890d68d770342962ac745f3cec7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Apply the mockup night treatment to Home, shared weather and delivery when body data-time is night. Preserve day, weather variants and accessible motion.

## Non-goals

Do not change shared layout, profile, weather provider, backend or the night controller.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The existing body attribute controls time; absence means day.
- **Questions asked:** The owner confirmed shared backdrop night styling applies on all routes.
- **Beyond the ask:** Preserve legibility, motion controls and behavior across weather states.
- **Raw material:** Night mockup, Home and backdrop components, and existing browser tests.
- **Method and tools:** Scoped CSS and static decorative artwork; focused browser and Svelte checks.
- **Independent proof:** Browser checks verify day/night, weather, motion and delivery behavior.
- **Rewritten ask:** Implement the mockup night visuals and practical copy using the existing body attribute; preserve day, accessibility and weather, and verify in browser tests.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add scoped night palettes and static decorative sky to Home and shared weather.
2. Add delivery night artwork and copy without changing its lifecycle.
3. Run focused checks and record results.

## Progress
- 2026-11-09: Owner confirmed shared backdrop scope.
- Review follow-up: separated celestial opacity from the opaque sky, made cream panels opaque, and added weather-specific night copy and delivery lighting.

## Recall
### 2026-11-09T15:27:12+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/weather/WeatherBackdrop.svelte`
- `frontend/src/routes/home/+page.svelte`, `DeliveryScene.svelte`, `DeliveryScene.css`, `night-copy.ts`, `night-visual.e2e.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npm run check
  result: pass
- kind: command_ran
  command: npx playwright test src/routes/home/night-visual.e2e.ts
  result: 11 passed, including all nine weather variants and cream panel contrast
- kind: command_ran
  command: npx playwright test src/routes/home/delivery.e2e.ts src/routes/home/weather.e2e.ts src/routes/home/shared-weather.e2e.ts
  result: 52 passed, 1 failed (account weather preferences response shape)

## Blockers
- Account weather preferences e2e assertion fails against the current shared working tree.
- Full gate stops in backend tests because the configured PostgreSQL URL includes quotes and Pydantic rejects it.

## Terminal Status
- **Current state:** Implementation complete; full review gate failed in backend environment setup.
- **Next action:** Run the full review gate and resolve external failures with their owner.
- **PR:** none
- **Merge commit:** none

## Verification

- Full review gate: `uv run harness/bin/harness.py task update TASK-PG0020 --status READY_FOR_REVIEW --full` failed during `make verify-fast` on the backend database URL.
- Focused frontend checks are recorded under Claims.
