---
id: TASK-DK0158
title: "Refine paper settings workspace"
owner: "Dhruv Khatod"
branch: ""
base: "2720687ff192ad2653a5e1163f0fedea2a8ddd0e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-07"
updated: "2026-11-07"
---

## Goal

Make paper settings more spacious and newspaper-like, simplify delivery, remove the redundant homepage link, and report evidence-based animation opportunities.

## Non-goals

Do not implement the proposed cycling animation or change delivery scheduling behavior.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve accessibility, validation feedback and responsive layout.
- **Raw material:** Existing settings components, preview, homepage navigation and tests.
- **Method and tools:** Inspect callers, update focused tests before code, audit motion, run frontend and full verification.
- **Independent proof:** Automated tests and full verification gate, with browser checks where available.
- **Rewritten ask:** Collapse settings groups initially, fit the paper without the caption, simplify delivery, restyle sidebar and action, remove the redundant homepage link, and report animation ideas.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect existing components, callers, layout and tests.
2. Add regression tests and implement the approved changes.
3. Verify and report animation opportunities.

## Progress
- 2026-11-07: Owner approved the proposed changes and requested an animation audit, not implementation of the cycling idea.
- Implemented initial changes. Preview block selection now opens its containing group.
- Existing settings e2e tests need migration because they assume all groups start open.

## Recall
### 2026-11-07T00:08:55+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Settings components and Playwright regression tests in frontend/.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: cd frontend && npm run check
  result: pass
- kind: command_ran
  command: cd frontend && npx playwright test src/routes/papers/settings.e2e.ts src/routes/papers/settings.outline.e2e.ts --grep 'shows the schedule without|saves new days|a block on the drawing' --reporter=line --workers=2
  result: 3 passed

## Blockers
- None.

## Terminal Status
- **Current state:** Full verification passed after migrating affected tests.
- **Next action:** Mark done and commit.
- **PR:** none
- **Merge commit:** none

## Verification

Full gate: `uv run harness/bin/harness.py task update TASK-DK0160 --status READY_FOR_REVIEW --full` — passed on the final code revision (`make verify-full`).
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
