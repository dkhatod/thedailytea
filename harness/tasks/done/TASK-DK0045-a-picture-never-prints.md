---
id: TASK-DK0045
title: "A picture never prints wider than the paper"
owner: "Dhruv Khatod"
branch: ""
base: "60623217fdabbd927c279afacb5fa974600786f5"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-21"
updated: "2026-10-31"
---

## Goal

No picture drawn by the renderer can be wider than its containing measure:
an image whose own width would exceed the column or the paper prints shrunk
to fit, keeping its ratio, instead of overflowing and being clipped by the
sheet.

## Non-goals

- No change to the composer's row *charge* (`_picture` already caps boxes at
  column/measure width; the defect is the drawn width, not the reservation).
- No new dimensions in `display.runs`; the rows stay the contract.
- No re-pagination of stored editions. The fix is in the drawing layer, so
  older editions pick it up, which is the point.
- The plate keeps `object-cover`: its box is the frozen `plate_aspect`, and a
  photograph cropped to that frame is the design (docs/page-contract.md §6).

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** cap the placeholder the same way, so a missing wide
  picture reserves the same bounded box as a present one; and keep the cap in
  one place (`Media.svelte`) so every call site (plates, tiles, figure runs,
  inline pictures, article view) is covered, not just the one that bit.
- **Raw material:** `frontend/src/lib/renderers/Media.svelte` (`natural`
  draws `w-auto h-full`: at a fixed row height the browser takes the
  intrinsic width, so a 1503×65 divider drawn in a 1-row box prints ~600 px
  wide, and `PlacedSheet.svelte`'s `overflow-hidden` then clips it). The
  composer's intent in `layout.py::_picture` (rule at 25% of column, small at
  own size, picture at the measure) is all ≤ column width, so a width cap at
  the container restores it. `PlacedSheet.svelte:107` proves the overflow was
  being hidden, not laid out.
- **Method and tools:** TDD — a failing render test in
  `media.render.test.ts` (and `blocks.render.test.ts` for the measured
  figure), then the minimal class fix in `Media.svelte`; vitest +
  svelte-check via `make verify-fast`.
- **Independent proof:** `make verify-fast` green (ruff, Pyrefly,
  import-linter, pytest, svelte-check, vitest) and the new render tests
  asserting the cap; the cap is CSS (`max-w-full` on the drawn image and its
  placeholder), so no picture can exceed its container in any renderer
  path, plate or body.
- **Rewritten ask:** make every picture an edition draws shrink to its
  container when its own width would exceed it — paper, column, or plate box
  — keeping ratio and the row charge, instead of overflowing and getting
  clipped by the sheet.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Failing render tests: `natural`/`fill` Media and a measured figure run
   must carry a width cap.
2. Add the cap in `Media.svelte` (img + placeholder); confirm no other
   call site can exceed its container.
3. `make verify-fast`, capture, gate to READY_FOR_REVIEW.

## Progress
- 2026-10-21: task created; recalled layout/rendering/frontend; the
  TASK-DK0039 capture (renderer drawing a different box than the composer
  reserved) is the same defect class and was logged with `harness use`.
- 2026-10-21: RED (3 render tests failing on the missing width cap), GREEN
  (`max-w-full` on the Media img and placeholder), full vitest 354/354,
  `make verify-fast` green. `harness check` seam warnings are the branch's
  uncommitted backend reformat, not this diff.
- 2026-10-21: second root cause, same ask. The user's preloaded edition
  (frozen by the old backend, new frontend) clipped a wide tweet screenshot:
  the figure run drew the picture `object-cover` in its 14-row box, filling the
  box by height and cutting the picture's own sides. The box is backend-frozen
  and already ≤ paper; the clip is a frontend draw. Fix: the PlacedSheet figure
  run now draws `fit="contain"` — the whole picture fits the reserved rows,
  wide ones narrowed, spare rows left as paper. RED→GREEN in
  `reader.render.test.ts` (13→14, the new test asserts no `object-cover` on a
  body figure), full vitest 370/370, svelte-check 0 errors. Docs: the
  page-contract picture row no longer says "cropping"; the plate remains the
  only cover-cropped picture. Lesson captured.

## Recall
### 2026-10-21T12:48:45+00:00 layout: INBOX, INBOX
### 2026-10-21T12:48:59+00:00 rendering: INBOX
### 2026-10-21T12:49:00+00:00 frontend: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: command_ran
  command: npx vitest run (frontend)
  result: 370 passed (15 files in reader+renderers; full run 370/370)
- kind: file_exists
  path: frontend/src/lib/renderers/Media.svelte
- kind: criterion_met
  criterion: no picture the renderer draws can be wider than its containing measure
  evidence: max-w-full on the Media img and its hatched placeholder; render tests in media.render.test.ts and blocks.render.test.ts assert the cap
- kind: criterion_met
  criterion: a wide body picture prints whole inside its reserved figure box, never cut at the sides
  evidence: PlacedSheet figure run draws fit="contain"; reader.render.test.ts asserts the figure img carries object-contain and not object-cover

## Blockers
- none

## Terminal Status
- **Current state:** IN_PROGRESS — implementation verified, awaiting review gate
- **Next action:** `harness task update TASK-DK0045 --status READY_FOR_REVIEW`
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
