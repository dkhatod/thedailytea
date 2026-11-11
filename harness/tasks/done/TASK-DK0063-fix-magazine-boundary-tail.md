---
id: TASK-DK0063
title: "fix magazine boundary tail e2e flake"
owner: "Dhruv Khatod"
branch: "fix/magazine-tail-e2e-flake"
base: "6e0144283ad9421fd85096ec280608627c842cfe"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-23"
updated: "2026-10-23"
---

## Goal

The `a trackpad turn tail cannot skip the boundary choreography` e2e test
(`frontend/tests/magazine-choreography.e2e.ts`) passes deterministically on
main: a dispatched wheel push and its momentum tail always land inside the
reader run's quiet window, so the test no longer depends on Playwright
round-trip latency. No reader behavior changes.

## Non-goals

- No changes to `frontend/src` gesture, input, or scene code: the 220 ms
  quiet window that separates a tail from a fresh push is the designed
  behavior (ADR-0025), and the same test's second half asserts that a fresh
  push after quiet does interrupt.
- No changes to the other e2e files or to the CI ignore list.

## Definition
- **Beyond the ask:** A top test engineer would not just re-run the red test
  until it passes. They would establish that the failure mode (tail arriving
  after the run's quiet window, so it is treated as a fresh push) is a test-
  timing artifact, not a product defect, verify the product behavior is what
  ADR-0025 specifies, make the test's event timing deterministic, and check
  the rest of the suite for the same pattern.
- **Raw material:** The CI logs of the two failing main runs (run
  40007647558 after PR #66, run 39965856360 after PR #62 — identical
  assertion: `data-scene-skips` expected "0", received "1", with
  `data-scene-paused` still set); `frontend/src/lib/reader/input.ts`
  (onWheel spent-run branch, `quietWheel`, `settleHero`); `frontend/src/lib/
  reader/gestures.ts` (`spentWheelPulse`, QUIET_MS = 220); `frontend/src/lib/
  reader/commands/magazineScene.ts` (`changeMagazineScene`, `settleScene` →
  `skipTransition`); `frontend/tests/magazine-choreography.e2e.ts` lines
  229-260.
- **Method and tools:** Trace the failing assertion back to the only call
  path that increments the skip counter (`settleScene` → `skipTransition` on
  the live scene), then audit the wheel handler for the state that path
  requires. Fix by dispatching the push and its tail in one `page.evaluate`
  round-trip. Verify with `npx playwright test` on the file, 8× repeats of
  the fixed test in both directions, and the full CI subset (88 tests, 4
  workers, CI=true, same ignore list as `.github/workflows/e2e.yml`).
- **Independent proof:** The full CI-eligible e2e subset passes locally with
  the same worker count and ignore list the failing job used; the repeated
  runs of the fixed test show no dependence on inter-event latency; the
  second half of the test (fresh push after 250 ms quiet increments the skip
  counter) still passes, so the product rule is unchanged.
- **Rewritten ask:** Make the boundary-choreography tail test in
  `frontend/tests/magazine-choreography.e2e.ts` deterministic — its tail
  events must arrive inside the wheel run's quiet window regardless of test
  runner latency — without changing reader gesture behavior, and prove it
  against the full CI e2e subset.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Trace the CI failure to the code path that sets `data-scene-skips`.
2. Confirm the app behavior (quiet window) is by design; fix the test timing.
3. Verify: file run, 8× repeats, full CI subset (88 tests, 4 workers).

## Progress
- 2026-10-23: Root cause found — the test dispatched the 120 px push, awaited
  `data-scene-paused` (Playwright 100 ms poll + CDP round-trip), then sent the
  four 18 px tail events in separate round-trips. When the total gap exceeded
  QUIET_MS (220 ms) the spent run was cleared by `quietWheel`, the tail was
  treated as a fresh push, and `settleHero` → `skipTransition` skipped the
  boundary scene. Two identical main failures (post PR #62 and post PR #66)
  confirm the race; pre-ADR-0025 code had the same fall-through, so the race
  predates the rearm change. Fix: push + tail in one `page.evaluate`.
  Verified: file 22/22, fixed test 16/16 over 8 repeats, CI subset 88/88.
  Frontend `harness recall` consulted; the single-sample timing capture
  (23916b29) is the same class of lesson — recall recorded in this file.

## Recall
### 2026-10-23T19:29:29+00:00 frontend: RULE-009, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- PR (pending open)

## Claims
- kind: command_ran
  command: CI=true npx playwright test (frontend, 88 tests, 4 workers)
  result: 88 passed
- kind: command_ran
  command: npx playwright test magazine-choreography -g "trackpad turn tail" --repeat-each=8
  result: 16 passed
- kind: criterion_met
  criterion: the boundary tail test no longer depends on round-trip latency
  evidence: push and tail dispatched in one page.evaluate; 16/16 repeats green

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW
- **Next action:** human review, then `task done` with the PR URL
- **PR:** https://github.com/dkhatod/thedailytea/pull/68
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
