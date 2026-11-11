---
id: TASK-PG0021
title: "Verify weather time viewport matrix"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "72a8e1e45897d890d68d770342962ac745f3cec7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Run 54 Home browser cases and 18 normal-motion delivery cases covering nine weather themes and day and night; report exact results.

## Non-goals

No product code changes; no claim of human visual or real-provider verification.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Verify Home with real frontend state and mocked forecasts in Chromium; viewport heights are fixed at 900 pixels.
- **Questions asked:** None needed — one reasonable approach for focused browser verification.
- **Beyond the ask:** Detect broken weather propagation, night rendering, and viewport overflow, not merely successful page loads.
- **Raw material:** Current components, weather mapping, and existing browser fixtures.
- **Method and tools:** Parameterized Playwright tests with mocked weather and solar observations and measurable DOM and CSS assertions.
- **Independent proof:** Each of 54 named browser tests reports pass or failure.
- **Rewritten ask:** Verify nine weather themes in both solar states at three widths on Home, report exact failures and limits, and leave product code unchanged. This is routine test work.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Reuse existing forecast fixtures and mock solar data.
2. Assert theme, time, visuals, geometry and controls for all cases.
3. Run focused matrix and record results.

## Progress
- 2026-11-09: Added and ran a mocked Chromium matrix after night visuals landed.
- 2026-11-09: Added normal-motion delivery coverage for all 18 weather and time combinations, including baseline day gradients and skip behavior.

## Recall
### 2026-11-09T15:36:14+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/routes/home/weather-matrix.e2e.ts`
- `frontend/src/routes/home/delivery-matrix.e2e.ts`
- Playwright viewport screenshot attachments in `frontend/test-results/`.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npx playwright test src/routes/home/weather-matrix.e2e.ts --workers=2 --reporter=line
  result: pass; 54 tests in Chromium, 28.4 seconds, one worker.
- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-PG0021 --status READY_FOR_REVIEW --full
  result: failed on both revisions in make verify-fast backend tests because the PostgreSQL URL contains literal quotes.
- kind: command_ran
  command: npx playwright test src/routes/home/delivery-matrix.e2e.ts --workers=2 --reporter=line
  result: pass; 18 tests in Chromium, 31.0 seconds, one worker.
- kind: file_exists
  path: frontend/src/routes/home/weather-matrix.e2e.ts

## Blockers
- Full review gate failed in backend test setup: PostgreSQL test URL contains literal quotes and Pydantic rejects it. Product and environment configuration are outside this task.

## Terminal Status
- **Current state:** Both focused matrices passed; full review gate failed in backend test setup on the final revision.
- **Next action:** Correct the test database URL and rerun `uv run harness/bin/harness.py task update TASK-PG0021 --status READY_FOR_REVIEW --full`.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
