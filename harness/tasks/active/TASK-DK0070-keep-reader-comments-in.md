---
id: TASK-DK0070
title: "Keep reader comments in place and polish composer"
owner: "Dhruv Khatod"
branch: ""
base: "fa1a894ea8adef4eeaaa60454713a26fc0ee59fc"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-30"
updated: "2026-10-30"
---

## Goal

Saving a reader comment keeps the reader at the same scroll position. The inline/below-article comment composer is styled as a deliberate, polished card with clear quote, writing field, and action hierarchy.

## Non-goals

Do not change comment data or persistence semantics, redesign existing comment cards, or use browser DevTools/manual Playwright visual inspection; ask the user to verify the visual result.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Keep the composer accessible and visually consistent with the reader's current light, sepia, or night palette and narrow viewport layout.
- **Raw material:** `harness-local/scratch/createcomment.png`, `frontend/src/lib/reader/ArticleReader.svelte`, `frontend/src/lib/reader/CommentCard.svelte`, and `frontend/src/lib/reader/article.render.test.ts`.
- **Method and tools:** Follow TDD; preserve the scroll container's position around the async create/update and polish existing composer styles without adding a component or dependency. Run focused unit tests and Svelte checks; do not inspect with Chrome DevTools or manually run Playwright.
- **Independent proof:** A regression test for scroll restoration plus focused render/style assertions, passing Vitest and Svelte check; the user may visually verify the UI.
- **Rewritten ask:** In reader view, keep my place when I save a comment and make the comment composer look finished and polished.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add focused regression coverage for scroll preservation and composer presentation.
2. Restore the reader scroll position after successful comment creation and improve composer hierarchy/focus styling.
3. Run focused automated checks, inspect the diff, and ask the user to visually verify.

## Progress
- 2026-10-30: Added scroll restoration after comment creation and unified below-article/inline composer card and focus styling. Added narrow-reader assertions for scroll stability and computed styles. Focused checks pass. User confirmed the visual result looks good. Full verification fails in 59 wider-suite Playwright journeys.

## Recall
### 2026-10-30T15:39:45+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/reader/ArticleReader.svelte`
- `frontend/tests/notebook.e2e.ts`

## Claims
- kind: command_ran
  command: `npm run test:e2e -- --grep 'anchored production reader preserves annotation creation and removal semantics'`
  result: pass (1 test)
- kind: command_ran
  command: `npm run test:unit -- --run src/lib/reader/article.render.test.ts`
  result: pass (8 tests)
- kind: command_ran
  command: `make verify-fast`
  result: pass (ruff, Pyrefly, import-linter, 725 backend/harness tests, Svelte check)
- kind: command_ran
  command: `make verify-full`
  result: fail (293 passed, 59 Playwright failures in wider suite; includes strict-mode locator failures outside this change)
- kind: criterion_met
  criterion: Saving a reader comment keeps the reader at the same scroll position.
  evidence: Focused E2E asserts unchanged scrollTop after creation at 676px viewport.
- kind: criterion_met
  criterion: The inline/below-article comment composer is polished.
  evidence: Focused E2E asserts card radius and shadow at 676px; user visual review requested.

## Blockers
- `make verify-full` remains blocked by 59 Playwright failures in the wider suite; failures include strict-mode locator errors outside this change.

## Terminal Status
- **Current state:** BLOCKED; targeted checks pass, full suite does not.
- **Next action:** Triage the wider Playwright failures before review.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
