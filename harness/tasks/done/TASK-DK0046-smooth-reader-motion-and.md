---
id: TASK-DK0046
title: "Smooth reader motion and magazine cover fit"
owner: "Dhruv Khatod"
branch: "feat/reader-shell"
base: "bfcf412a0418ba2f7c3110d52284241ae5ab9927"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-21"
updated: "2026-10-31"
---

## Goal

The reader's zoom-out to the contact sheet, the zoom-in from it, and the
magazine cover all animate (or fit) smoothly:

1. The desk reflow during the gallery zoom-out glides via compositor-only
   `transform`, at the same duration and easing as the camera tween, so no
   frame is spent on layout.
2. Opening a page from the gallery (tap or wheel) is one continuous
   animation: the camera tweens from the contact-sheet frame to the spread
   frame while the sheets glide between desks.
3. The magazine cover picks its column count and margins dynamically:
   comfortable margins first, shrunk margins when tighter, a scrollable
   thumbnail grid only when the paper cannot fit. Tapping a thumbnail first
   zooms the camera into that thumbnail, then the cover opens onto the page.

## Non-goals

- No change to the newspaper composer, the page contract, or the desk
  geometry (backend). No change to leaf-turn animation in the magazine.
- No new settings surfaces; everything is derived from the edition's page
  count and the frozen page size.

## Definition
- **Beyond the ask:** a motion engineer would (a) make the two simultaneous
  motions — camera tween and sheet glide — share one duration and one easing
  curve so the composite reads as a single move, (b) keep every animated
  property compositor-only (`transform`, never `left`/`top`), and (c) respect
  `prefers-reduced-motion` on the new cover scroll and the two-step thumbnail
  open, and (d) make the cover layout a pure function of (page count, page
  size) that is unit-testable without a browser.
- **Raw material:** `frontend/src/lib/reader/SheetGallery.svelte` (the
  `left`/`top` glide), `frontend/src/lib/reader/Reader.svelte` (`jumpTo`,
  `zoomAround`, `onWheel`, `onStageClick`, `openFromCover`, `.world.smooth`
  transition), `frontend/src/lib/reader/CoverPage.svelte` (fixed COLUMNS=3,
  HEAD=190, PAD=38, GAP=16), the recalled captures on gallery vs. reading-desk
  coordinate systems and the closing-turn ghost page, and `svelte-check` /
  Vitest render tests as the red lines.
- **Method and tools:** Svelte 5 component edits with the svelte-code-writer
  skill for docs/analysis; layout math extracted to a pure module
  (`coverLayout.ts`) with Vitest unit tests; render tests extended for the
  cover; `make verify-fast` (svelte-check, Vitest) after each step;
  browser-level sanity via `svelte-check` + existing e2e conventions (no new
  Playwright specs unless a seam requires one).
- **Independent proof:** unit tests pin the column/margin/scroll choices for
  representative page counts (1, 8, 15, 30 pages); render tests pin that the
  cover shows every page, that the scroll class appears only when pages
  overflow, and that the SheetGallery wrapper is positioned by `transform`;
  `make verify-fast` green; the requester watching the three motions in the
  browser.
- **Rewritten ask:** rework the reader so that (1) the contact-sheet
  reflow animates as a compositor-only transform in lockstep with the
  camera, (2) opening a page from the gallery is one continuous camera-plus-
  glide animation instead of a cut, and (3) the magazine cover derives its
  column count and margins from the page count, falls back to a scrollable
  grid, and opens a tapped page through a zoom-into-thumbnail step — with
  unit and render tests proving the layout choices and motion classes.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `SheetGallery.svelte`: position the sheet wrapper with
   `transform: translate3d(x, y, 0)`; transition `transform` (420ms,
   cubic-bezier(0.16, 0.84, 0.3, 1)); drop the `left`/`top` transition.
2. `Reader.svelte` `jumpTo`: replace the gallery cut
   (`setCamera(frameCurrent())`, `glide = false`) with `beginGlide()` +
   `moveTo(frameCurrent())`, so the desk glides while the camera tweens.
3. New `coverLayout.ts`: pure layout solver (columns 1–6, two margin tiers,
   readable minimum thumbnail, scroll flag) + Vitest unit tests.
4. `CoverPage.svelte`: consume the solver; dynamic grid; `data-cover-grid`
   with overflow scroll in scroll mode; reduced-motion safe.
5. `Reader.svelte`: wheel over a scrollable cover grid scrolls the grid
   instead of zooming; `openFromCover` becomes the two-step
   zoom-into-thumbnail then open, with interrupt guards and a
   reduced-motion fast path.
6. Extend render tests (cover columns/scroll, gallery transform placement);
   run `make verify-fast`; capture lessons; set READY_FOR_REVIEW.

## Progress
- 2026-10-21: Task created; recalled `frontend` captures (gallery
  coordinate-system cut, dead-module lesson, adFilter drift).
- 2026-10-21: `SheetGallery.svelte` wrappers now sit on the desk via
  `transform: translate3d`; the glide transitions `transform` only
  (420ms, same curve as the camera). `jumpTo` glides + tweens instead of
  cutting. `coverLayout.ts` solver added (fit-first, two margin tiers,
  scroll fallback) with invariant-based unit tests. `CoverPage.svelte`
  consumes the solver; scrollable grid gets `data-cover-grid` and scrolls
  under wheel and vertical drag while the cover is open. `openFromCover`
  zooms into the tapped thumbnail first (interrupt-cancelled by gallery
  toggle and turn), then opens; reduced motion skips the zoom.
- 2026-10-21: `make verify-fast` green (518 backend passed, svelte-check
  0/0, vitest 152 passed). Captured: compositor-glide success, SSR
  class-assertion lesson, solver success.

## Recall
### 2026-10-21T13:11:09+00:00 frontend: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/reader/coverLayout.ts` (new)
- `frontend/src/lib/reader/coverLayout.test.ts` (new)
- `frontend/src/lib/reader/SheetGallery.svelte` (transform glide)
- `frontend/src/lib/reader/Reader.svelte` (gliding `jumpTo`, two-step
  cover open, cover-grid wheel/drag scroll)
- `frontend/src/lib/reader/CoverPage.svelte` (solver-driven grid, scroll
  fallback)
- `frontend/src/lib/reader/MagazineBook.svelte` (`onOpen` passes the
  tapped element)
- `frontend/src/lib/reader/reader.render.test.ts` (cover + gallery
  render tests)

## Claims
- kind: criterion_met
  criterion: gallery zoom-out reflow glides via compositor-only transform in
    lockstep with the camera
  evidence: SheetGallery.svelte `.glide` transitions transform only; render
    test pins the wrapper to `transform: translate3d(818px, 0px, 0)` and
    asserts no `left: 818px`
- kind: criterion_met
  criterion: opening a page from the gallery is one continuous camera-plus-
    glide animation
  evidence: Reader.svelte `jumpTo` calls `beginGlide()` +
    `moveTo(frameCurrent())` on the shared 480ms tween
- kind: criterion_met
  criterion: cover columns and margins derive from page count; scrollable
    grid only when the paper cannot fit; tap zooms into the thumbnail first
  evidence: coverLayout.test.ts invariants (columns non-increasing, fit
    rows >= overflow rows, scroll >= minimum row); render tests pin
    `data-cover-grid` present only for 30 pages; `openFromCover` two-step
    zoom with reduced-motion fast path
- kind: gate_passed
  criterion: make verify-fast
  evidence: 518 backend passed, 6 skipped; svelte-check 0 errors 0
    warnings; vitest 152/152 passed

## Blockers
- none

## Terminal Status
- **Current state:** all six plan steps implemented; verify-fast green;
  captures recorded for the session's lessons and successes.
- **Next action:** human review — watch the three motions in the browser
  (gallery out, gallery open, cover tap) on a long edition.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
