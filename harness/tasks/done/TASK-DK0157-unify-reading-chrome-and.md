---
id: TASK-DK0157
title: "Unify reading chrome and quiet edition state"
owner: "Dhruv Khatod"
branch: ""
base: "2720687ff192ad2653a5e1163f0fedea2a8ddd0e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-06"
updated: "2026-11-11"
---

## Goal

Remove the site masthead on edition routes. Keep Home and Notebook accessible in both reader paths. Remove the intrusive quiet-section overlay from the placed reader and suppress redundant details for wholly empty fallback editions.

## Non-goals

Do not change composition, persisted editions, or quiet-section details in partially populated editions.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Explain the fallback path and preserve navigation and section transparency in all states.
- **Raw material:** Screenshot, reader and layout source, current and historical Git revisions, edition fixtures.
- **Method and tools:** Trace the rendering paths; add regression tests before the smallest Svelte changes; verify the full frontend gate.
- **Independent proof:** Automated rendered-state and route tests, plus full verification.
- **Rewritten ask:** Give edition reading a focused masthead-free surface with Home and Notebook in both paths; avoid duplicate whole-edition quiet notices while retaining useful partial-section explanations.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Trace empty-edition data and reader fallback; recall frontend guidance.
2. Test and implement route chrome, fallback navigation, and conditional quiet notices. Keep the existing component boundaries unless a split is needed.
3. Run full verification and document evidence and blockers.

## Progress
- 2026-11-06: Owner confirmed navigation in both reader paths and quiet details for partially populated editions. After encountering the obstructive overlay on a new account, the owner reported that it prevented reading; remove the floating notice from the placed reader.

## Recall
### 2026-11-06T23:42:52+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-06T23:42:52+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/routes/+layout.svelte`, `frontend/src/lib/layout/EditionPage.svelte`, and their regression tests.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: cd frontend && npx vitest run src/lib/layout/EditionPage.render.test.ts
  result: 34 passed
- kind: command_ran
  command: cd frontend && npx playwright test src/routes/papers/edition.e2e.ts -g 'the edition reader has no site masthead'
  result: 1 passed
- kind: criterion_met
  criterion: The fallback reader preserves Home and Notebook and suppresses redundant all-empty section notices.
  evidence: EditionPage.render.test.ts and edition.e2e.ts

## Blockers
- none

## Terminal Status
- **Current state:** Full gate passed after updating the onboarding assertion for the removed masthead.
- **Next action:** Commit the changes.
- **PR:** none
- **Merge commit:** none

## Verification

`uv run harness/bin/harness.py task update TASK-DK0157 --status READY_FOR_REVIEW --full`: passed (`make verify-full`).
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
