---
id: TASK-DK0050
title: "The reader backs out on the paper's prior-page input"
owner: "Dhruv Khatod"
branch: ""
base: "bfcf412a0418ba2f7c3110d52284241ae5ab9927"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "reader"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0049"]        # e.g. ["TASK-041"]
created: "2026-10-21"
updated: "2026-10-31"
---

## Goal

Leaving reading view uses the paper's own language for going back. The
horizontal run that moves the newspaper to its prior page (`dir === -1`) closes
the reader, and so do the left arrow, Esc, the back arrow and the browser's
back button. The story itself never moves: reading view is still, a vertical
scroll reads the article, and a drag across the story is a text selection, not
an exit. Every one of those exits lands on the exact view the reader came from.
The momentum of the scroll that closes the reader is spent by the closing, so it
cannot turn a page on the paper behind it.

## Non-goals

- The article surface never translates. (The drag-to-dismiss build, TASK-DK0047,
  was rejected in review and removed.)
- No new routes, no article URL, no swipe-to-open.
- No change to the paper's own turn or camera machinery.

## Definition
- **Beyond the ask:** stop translating the article; reuse the paper's *existing*
  direction convention (`dir === -1` means prior, in `step`/`turn`) instead of
  inventing a reader-local one, so the two surfaces cannot drift apart. Use the
  paper's own run rules (`axisOfDelta` + `feedRun` at `TURN_TRAVEL`) so a
  momentum tail stays inside one spent run and cannot close twice. Keep vertical
  wheel scrolling native and un-prevented, and never swallow arrow keys while a
  caret is in a note.
- **The tail, not just the gesture:** the run that closes the reader keeps
  delivering wheel events after the reader unmounts, and the paper's own wheel
  handler is live again by then — so the same flick turns a page behind the
  closing reader. The exit must announce itself to the paper, which mutes its
  wheel and renews that mute on every event until the run is quiet, then hands
  control back. This is a two-sided contract, not something the reader can fix
  alone.
- **Raw material:** `docs/mockups/reader/newspaper-2x2-zoom.html` (the movement
  the requester pointed at: "swipe to move between pages", `pageInDirection`);
  `frontend/src/lib/reader/Reader.svelte` `onWheel`/`turnFromWheel`/`step`
  (dir −1 = prior); `frontend/src/lib/reader/gestures.ts`
  (`axisOfDelta`, `feedRun`, `TURN_TRAVEL`); `frontend/src/lib/reader/Reader.svelte`
  `openArticle`/`closeArticle` (camera state survives the overlay);
  `harness/tasks/active/TASK-DK0047-swipe-from-the-left.md` (the rejected build).
- **Method and tools:** Playwright specs in `frontend/tests/reader.e2e.ts`
  written against the behaviour (horizontal scroll exits, vertical scroll does
  not, a drag never transforms the surface, left arrow exits to the same camera);
  `svelte-autofixer`; `make verify-fast`.
- **Independent proof:** Playwright drives real wheel, pointer and keyboard input
  through the component, asserts the computed transform stays `none`, and
  compares the paper camera before and after the exit. `make verify-fast` covers
  the rest of the repo.
- **Rewritten ask:** make the reader exit on exactly the input that moves the
  newspaper to its prior page, plus the left arrow, Esc, the back arrow and
  browser back, without ever sliding the article text, and land back on the
  view the reader left.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. (Superseded build) touch/edge swipe with surface follow — rejected in review,
   reverted.
2. Write the specs for the delivered behaviour: horizontal scroll exits; vertical
   scroll keeps the story and scrolls it; a drag leaves the surface untransformed;
   the left arrow exits to the same camera.
3. Implement in `ArticleReader.svelte`: drop the pointer drag and the transform;
   add `onWheel` using `axisOfDelta` + `feedRun(..., TURN_TRAVEL)` and close on a
   `turn` phase with `dir === -1`; add `ArrowLeft` to the keydown handler.
4. Momentum: the reader reports a wheel exit through `onWheelBack`, and
   `Reader.svelte` mutes its own wheel handler, resetting the fresh run and
   renewing the mute on every event until `QUIET_MS` of quiet.
5. `make verify-fast`, then gate.

## Progress
- 2026-10-21: task created as "a touch swipe from anywhere exits the reader"
  (surface followed the finger).
- 2026-10-21: requester rejected the article-drag design — "reader view is
  distraction-free"; asked for the newspaper's prior-page movement instead.
  Retitled. Reverted the pointer drag, the `translateX` transform, `touch-action:
  pan-y` and the `.pulling` rule; replaced with the paper's wheel-run path plus
  `ArrowLeft`.
- 2026-10-21: specs rewritten (the old edge-drag and touch-swipe specs asserted
  the rejected behaviour and are gone). 31/31 reader specs pass, svelte-autofixer
  0 issues, `make verify-fast` green (523 backend tests, svelte-check 0 errors).
- 2026-10-21: follow-up from review — the closing scroll's momentum carried into
  the paper and turned a page. Spec written red first (paper read in to B1–C1,
  article opened, wheel run exits, tail still arriving: without the fix the paper
  jumped back to A1–A2). Fixed with the `onWheelBack` contract and the renewing
  mute; the spec's last step also proves the paper answers the wheel again once
  the tail is quiet. 32/32 reader specs pass.

## Recall
### 2026-10-21T15:03:00+00:00 frontend: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
- kind: command_ran
  command: make verify-fast
  result: pass (523 passed, 6 skipped; svelte-check 0 errors, 0 warnings)
- kind: command_ran
  command: npx playwright test tests/reader.e2e.ts
  result: 31 passed
- kind: criterion_met
  criterion: the input that moves the newspaper to its prior page also closes
    the reader
  evidence: spec "a horizontal scroll goes back to the paper, the way it moves to
    the prior page" dispatches four -30 px horizontal wheels (TURN_TRAVEL 96) and
    asserts the surface is gone and A1–A2 is back
- kind: criterion_met
  criterion: the story never moves
  evidence: spec "dragging across the story never slides it out of the reader"
    asserts the computed transform is `none` mid-drag
- kind: criterion_met
  criterion: a vertical scroll still reads the article and never exits
  evidence: spec "a vertical scroll reads the story, and never leaves it" asserts
    the surface stays and scrollTop > 0
- kind: criterion_met
  criterion: the left arrow returns to the exact view the reader came from
  evidence: spec "the left arrow backs out to the exact paper view" compares the
    `.world` camera transform before opening and after backing out
- kind: criterion_met
  criterion: the momentum that closes the reader does not turn a page behind it
  evidence: spec "the momentum that closes the reader does not turn a page behind
    it" — read to a later spread, exit the article with a wheel run, send a
    10-event tail, assert the range is unchanged, then assert the paper turns
    again once the tail is quiet
- kind: criterion_met
  criterion: browser back closes the reader and a further back leaves the page
    (TASK-DK0049)
  evidence: spec "the browser back button closes the reader, and again leaves the
    page"

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW. Reader exits via the paper's prior-page
  scroll, Left arrow, Esc, the back arrow and browser back; the story never
  moves, and the closing scroll's momentum is spent before the paper sees it.
- **Next action:** review; then gate the branch (DK0042/DK0045/DK0049/DK0050) at PR.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
