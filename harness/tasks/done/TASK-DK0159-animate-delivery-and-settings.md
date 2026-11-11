---
id: TASK-DK0159
title: "Animate delivery and settings feedback"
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

Animate the delivery cyclist and add restrained settings motion where it improves feedback. Respect reduced motion and verify behavior.

## Non-goals

Do not change delivery scheduling or add decorative motion across the whole workspace.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Keep movement subtle, accessible, and limited to the open panel.
- **Raw material:** Delivery SVG, settings styles, existing motion and e2e coverage.
- **Method and tools:** Add tests first; use CSS transforms and reduced-motion fallbacks; verify in a browser.
- **Independent proof:** Automated motion checks and the frontend full verification gate.
- **Rewritten ask:** Animate the delivery cyclist and wind, and add any other genuinely useful settings motion without distraction.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect existing motion and add focused tests.
2. Animate cyclist and selected feedback with reduced-motion support.
3. Resolve settings test failures and run full verification.

## Progress
- 2026-11-07: Owner approved animation of the cyclist and other worthwhile motion.
- Added moving wheels, rider, leg and wind, plus a short panel entrance. Reduced-motion users see a still illustration.
- Updated the settings fidelity tests for collapsed groups and the new delivery action.

## Recall
### 2026-11-07T00:23:22+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- frontend/src/lib/settings/SettingsSurface.svelte
- frontend/src/lib/settings/desk/workbar.css
- frontend/src/routes/papers/settings.motion.e2e.ts

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: cd frontend && npx playwright test src/routes/papers/settings.fidelity.e2e.ts src/routes/papers/settings.motion.e2e.ts --reporter=line --timeout=15000 --workers=3
  result: 16 passed
- kind: command_ran
  command: cd frontend && npm run test:unit -- --run src/lib/settings/surface.render.test.ts
  result: 7 passed
- kind: command_ran
  command: cd frontend && npm run check
  result: pass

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
