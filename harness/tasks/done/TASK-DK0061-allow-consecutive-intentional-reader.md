---
id: TASK-DK0061
title: "Allow consecutive intentional reader scrolls without momentum page skips"
owner: "Dhruv Khatod"
branch: "feat/reader-wheel-rearm-spread-prepaint"
base: "8d8832a03a218e6b33f93415e05600b939c72947"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "reader"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-22"
updated: "2026-10-23"
---

## Goal

A completed wheel gesture turns at most one page. Its momentum tail is consumed regardless of direction; after quiet or a clear renewed wheel push following a faded tail, the next intentional scroll can turn another page in any direction.

## Non-goals

Do not change touch/drag navigation, page rendering or loading, keyboard navigation, or turn travel sensitivity.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Ensure a direction change or momentum wobble during the same tail cannot turn another page, and cover that behavior with regression tests.
- **Raw material:** `frontend/src/lib/reader/input.ts` wheel handling; `frontend/src/lib/reader/gestures.ts` and its tests; reported sequence: two downward scrolls currently require a rightward scroll to turn again.
- **Method and tools:** Reproduce the state-machine behavior in a focused test first (TDD), then make the smallest change in the shared wheel input flow; run focused frontend tests and project verification.
- **Independent proof:** Automated gesture/input tests show tails cannot skip, while a distinct new push or quiet interval re-arms a turn; `make verify-full` checks the full suite. Manual trackpad feel still needs confirmation.
- **Rewritten ask:** Change reader wheel handling so each scroll gesture turns at most one page, consumes tails in every direction, and accepts a distinct new push after the tail fades without waiting for total silence.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read wheel/gesture state machine and focused tests; add failing regressions for momentum in either direction and a fresh gesture after quiet.
2. Make the minimal input-state change and pass focused tests.
3. Run full verification, capture any useful lesson, and update task status.

## Progress
- 2026-10-22: First quiet-only fix passed tests, but the user reported repeated trackpad scrolls still locking. Added failing impulse and integration regressions. A spent run now detects a clear drop-then-rise push while retaining quiet fallback. Zero-delta events do not re-arm. Full verification passed. Updated the reader spec and drafted ADR-0025 for human review.

## Recall
### 2026-10-22T21:29:39+00:00 frontend: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/reader/input.ts`
- `frontend/src/lib/reader/commands/galleryScene.test.ts`
- `frontend/src/lib/reader/gestures.ts`, `frontend/src/lib/reader/gestures.test.ts`
- `docs/reader-rebuild-design.md`, proposed `docs/adr/0025-wheel-gesture-rearming.md`
- Local captures: `d0de4d7b-7d2d-4816-8428-56dd0f30b34c`, `c12679e5-af9a-4145-bda7-ad0b8571f907`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: `cd frontend && npx vitest run src/lib/reader/gestures.test.ts src/lib/reader/commands/galleryScene.test.ts`
  result: pass (25 tests)
- kind: command_ran
  command: `make verify-full`
  result: pass (ruff, Pyrefly, import-linter; backend/harness 932 passed, 6 skipped; svelte-check clean; frontend unit 465 passed; Chromium Playwright 141 passed)
- kind: criterion_met
  criterion: Each wheel gesture turns at most one page, and a distinct renewed push or quiet interval can turn again without a momentum skip.
  evidence: Regression in `frontend/src/lib/reader/commands/galleryScene.test.ts` and `frontend/src/lib/reader/gestures.test.ts`; full verification passed. Hardware trackpad behavior requires manual confirmation.

## Blockers
- none

## Terminal Status
- **Current state:** Implementation and full verification complete; awaiting review.
- **Next action:** Human review of proposed ADR and manual trackpad check; tune only with captured wheel timing if needed.
- **PR:** https://github.com/dkhatod/thedailytea/pull/62
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
