---
id: TASK-DK0160
title: "Refine settings disclosures and repair tests"
owner: "Dhruv Khatod"
branch: ""
base: "0d45a24d1c33c28f00915330b48058f3f79e175e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-07"
updated: "2026-11-07"
---

## Goal

Repair failing settings tests after the collapsed-default change and improve disclosure motion without sacrificing accessibility.

## Non-goals

Do not change settings semantics, scheduling, or add motion outside the settings workspace.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve keyboard, native disclosure semantics, reduced motion and interruptions.
- **Raw material:** Failing Playwright logs, disclosure styles, components, tests and existing task changes.
- **Method and tools:** Diagnose failures, explicitly open controls in tests, write motion regressions first, then verify with Playwright and full gate.
- **Independent proof:** Passing settings suite, reduced-motion checks and full verification.
- **Rewritten ask:** Fix the failing settings suite and make dropdown motion feel deliberate and newspaper-like without slowing interaction.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Diagnose test failures and migrate tests to the collapsed controls.
2. Add coverage and improve disclosure animation.
3. Run settings tests and full verification.

## Progress
- 2026-11-07: Updated settings tests to explicitly open the collapsed groups they exercise, and updated removed-copy assertions.
- Retuned the disclosure reveal with coordinated height, opacity, translation and chevron movement; existing reduced-motion behavior remains.
- The settings Playwright suite passed all 83 tests.

## Recall
### 2026-11-07T00:31:42+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- frontend/src/lib/settings/desk/folio.css
- frontend/src/routes/papers/settings.motion.e2e.ts
- frontend/src/routes/papers/settings*.e2e.ts

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: cd frontend && npx playwright test src/routes/papers/settings*.e2e.ts --reporter=line --timeout=15000 --workers=4
  result: 83 passed
- kind: criterion_met
  criterion: Settings tests exercise the collapsed-default controls.
  evidence: Settings Playwright suite above.

## Blockers
- None.

## Terminal Status
- **Current state:** Full verification passed.
- **Next action:** Mark done and commit.
- **PR:** none
- **Merge commit:** none

## Verification

Full gate: `uv run harness/bin/harness.py task update TASK-DK0160 --status READY_FOR_REVIEW --full` — passed (`make verify-full`).
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
