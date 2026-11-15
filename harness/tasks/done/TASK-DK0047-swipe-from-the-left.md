---
id: TASK-DK0047
title: "Swipe from the left edge closes the reader (superseded)"
owner: "Dhruv Khatod"
branch: ""
base: "bfcf412a0418ba2f7c3110d52284241ae5ab9927"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "reader"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-21"
updated: "2026-10-21"
---

## Goal

> **Superseded 2026-10-21.** This design (drag the article surface sideways,
> it follows the finger and commits on release) was rejected in review:
> "I don't want to click on the article and drag it to the side to move out of
> it, reader view is distraction-free." The code was removed. The delivered
> behaviour — back out with the paper's own prior-page input, story never
> slides — lives in **TASK-DK0050**. This file is kept for the record only.

A drag that starts within the left edge of the article reader and moves right
closes the reader (the surface follows the finger, capped, and commits on
release). Drags that start away from the edge, vertical scrolling, and text
selection are unaffected.

## Non-goals

- No swipe-to-open, no swipe on the paper surface itself (Reader.svelte page
  turns keep their own gesture machinery).
- No haptic/animation redesign; the back arrow, Esc, and focus return stay the
  primary exits.
- No new routes or history entries.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** the gesture must be provably safe against the reader's
  two existing touch behaviours (vertical scroll, text selection for
  highlighting/notes): it arms only from the edge zone, uses the run rules in
  `gestures.ts` so a wobbled run can never commit twice, and the accessible
  path (Esc, back button) remains the one that must always work.
- **Raw material:** `docs/reader-rebuild-design.md` (Camera and movement —
  runs, "the content follows the gesture", the 0.34 pull cap);
  `frontend/src/lib/reader/gestures.ts` (`feedRun`, `axisOfDelta`,
  `dragCommits`, `DRAG_TRAVEL`); the close path in
  `frontend/src/lib/reader/ArticleReader.svelte` (`onClose`, Esc handler) and
  `closeArticle` in `Reader.svelte` (focus return).
- **Method and tools:** TDD — Playwright surface test first (edge swipe closes;
  interior drag does not), then pointer-run handling in `ArticleReader.svelte`
  reusing the pure `gestures.ts` helpers; validate with `svelte-autofixer` and
  `make verify-fast`.
- **Independent proof:** the Playwright spec drives a real browser against the
  mounted surface (a unit test importing the module cannot prove wiring —
  recall: the adFilter lesson), and `make verify-fast` passes.
- **Rewritten ask:** add a pointer run to the article reader that arms only
  from the left-edge zone, pulls the surface rightward behind the finger with
  the reader's pull cap, and on release calls `onClose` iff the run is a
  committed rightward drag at or beyond the reader's drag threshold; all other
  input behaviour is unchanged.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Write the failing Playwright specs in `frontend/tests/reader.e2e.ts`
   (edge swipe closes; interior drag does not; pull feedback visible mid-run).
2. Implement the pointer run in `ArticleReader.svelte` using `feedRun`,
   `axisOfDelta`, `dragCommits`; transform the surface while the run is live;
   spring back on an uncommitted release.
3. Run the specs, `svelte-autofixer`, and `make verify-fast`.

## Progress
- 2026-10-21: task created; recalled the frontend domain (adFilter wiring
  lesson, coordinate-systems lesson).
- 2026-10-21: spec written first (red), pointer run implemented in
  ArticleReader.svelte; the red run exposed dragCommits' turn-direction
  convention (captured). 26/26 reader e2e pass, verify-fast and
  verify-full green, gated READY_FOR_REVIEW with --full.

## Recall
### 2026-10-21T13:44:34+00:00 frontend: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- frontend/src/lib/reader/ArticleReader.svelte (edge-swipe pointer run, pull
  transform, spring-back, reduced-motion and touch-action guards)
- frontend/tests/reader.e2e.ts (spec: edge swipe closes; interior drag does not)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npx playwright test tests/reader.e2e.ts
  result: pass (26/26, incl. the new edge-swipe spec)
- kind: gate_passed
  command: harness task update TASK-DK0047 --status READY_FOR_REVIEW --full
  result: make verify-full passed
- kind: criterion_met
  criterion: a left-edge drag that moves right closes the reader; interior
    drags, scrolling and selection are unaffected
  evidence: tests/reader.e2e.ts "a swipe from the left edge closes the reader, and a drag from the story does not"

## Blockers
- Rejected in review: dragging the article surface is distracting in a reading
  view. Superseded by TASK-DK0050 (the surface-drag code has been removed).
  Decide whether to delete this task file or close it at PR time.

## Terminal Status
- **Current state:** READY_FOR_REVIEW — swipe implemented, spec-first, gated with verify-full.
- **Next action:** review; `harness task done TASK-DK0047 --pr <URL>` at PR creation.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
