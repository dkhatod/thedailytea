---
id: TASK-DK0022
title: "Reader slice R1: the shell replaces the column"
owner: "Dhruv Khatod"
branch: "feat/reader-shell"
base: "1bf21b9c5bfaf42f70a42a59da2c4710bccd9e3d"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0021"]        # e.g. ["TASK-041"]
created: "2026-10-18"
updated: "2026-10-31"
---

## Goal

The edition route renders through a new `Reader` component that draws the
composer's frozen page grid with a camera, in two paces (paper with the shelf as
home, magazine without one), with the reader's choice of one or two pages, sticky
zoom with a floor at fit, spotlight focus, edge tabs that light every section a
group touches, and a toolbar holding zoom, text size and a contents list. The
same route still renders a complete, readable page stack with JavaScript
disabled. `plan.ts` and `estimate.ts` no longer decide what the reader sees.

Done means: the pure reader logic is unit-tested, `EditionPage.render.test.ts`'s
successor proves the server-rendered stack contains every page and every story,
and `make verify-fast` passes.

## Non-goals

- No database writes. `reader_prefs`, `item_reads` and `item_highlights` are
  slices R2–R4; R1 reads settings from `localStorage` and falls back to device
  defaults. `docs/adr/0014-reader-state.md` is drafted, not implemented.
- No article overlay, highlight or note (R3).
- No unread marks or resume (R4).
- `plan.ts` and `estimate.ts` stay in the tree for editions composed before
  schema 3 (no placement); they just stop being the source for placed editions.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** keep a server-rendered, no-JavaScript page stack under the
  camera, and put the camera's arithmetic in pure modules that are unit-tested
  without a browser. The request is "replace the reader"; a camera-only reader
  breaks the promise in `docs/layout-and-rendering.md` §5 that an edition reads
  without JavaScript, and untested geometry is the failure class that already
  bit this project twice (browser-side line counting, and a page nested inside
  another page).
- **Raw material:** `docs/reader-rebuild-design.md` (the approved design),
  `docs/mockups/reader-lab.html` (the interaction tone and the measured numbers:
  A4 700x990 sheets, fit padding, cost score `along + 1.6*across`),
  `frontend/src/lib/layout/page.ts` + `page.test.ts` (the stored-placement layer,
  18 passing tests), `types.ts` (`Edition`, `Placement`, `PageBox`), and the
  live mockup behaviour verified with Playwright.
- **Method and tools:** test-first in Vitest for `reader/settings.ts`,
  `reader/groups.ts`, `reader/camera.ts`, `reader/contents.ts` (red, then green);
  Svelte 5 runes for `Reader.svelte` and `ReaderToolbar.svelte`; the Svelte MCP
  tooling for component syntax; `svelte/server` `render()` for the no-JS stack
  test; Playwright against the dev server for the camera and keyboard behaviour.
- **Independent proof:** unit tests on pure functions, a server-render test that
  asserts every page letter and every headline is in the HTML with JS off, and
  `make verify-fast` (ruff, Pyrefly, import-linter, pytest, svelte-check).
- **Rewritten ask:** replace the current edition reader with the designed reader
  shell: frozen grid, two paces, 1|2 pages, sticky zoom floored at fit,
  spotlight, spread-aware edge tabs, toolbar with contents, magazine turn
  animation, and a readable server-rendered fallback.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `reader/settings.ts` — the reader's settings record, defaults by viewport,
   validation, and `localStorage` round-trip. Tests first.
2. `reader/groups.ts` — reading order, grouping by 1|2 pages, odd tails, the
   section letters a group touches, cost-scored neighbour + reading-order
   fall-through. Tests first.
3. `reader/camera.ts` — fit, floor at fit, zoom clamps, pan/step decisions from a
   drag or a wheel, and the settle target. Tests first.
4. `reader/contents.ts` — today's headlines grouped by section, in reading order,
   from placed pages. Tests first.
5. `Reader.svelte` + `ReaderToolbar.svelte` — thin components over 1–4.
6. Wire the edition route; keep a server-rendered stack as the base layer.
7. Verify: vitest, the server-render test, Playwright against `npm run dev`,
   `make verify-fast`.

## Progress
- 2026-10-18: the pure layer landed test-first: `settings.ts` (55 -> see Claims),
  `groups.ts`, `camera.ts`, `desk.ts`, `contents.ts`, each written red first. Three
  test failures were real signals and were fixed on the right side: the drag sign
  convention (the paper follows the hand, so dragging up is the same as dragging
  left), a fixture scoped inside a sibling test, and `20.5px` snapped to `20` by
  the ladder. The default text size moved from 17.5 to 17 because 17.5 is off the
  1.5px ladder from 14 and 17 is the composer's body size; the design doc and
  ADR-0014 were corrected with it.
- 2026-10-18: components landed. `ReaderToolbar` needed no `<style>` block: Tailwind
  4 refuses `@apply font-label` in a component without `@reference`, so the class
  strings are utilities and the test suite stays free of a Tailwind compile.
- 2026-10-18: verification so far is unit tests (172 in `lib/reader` + `lib/layout`)
  and `svelte-check` clean. NOT yet verified in a browser: the sample fixtures
  carry no `placement`, so a dev-server run exercises the fallback path only. A
  browser check needs an edition composed by the backend (slice 3b) or a fixture
  with placement.
- 2026-10-18: branch `feat/reader-shell` cut from `feat/renderer-placement`
  (1bf21b9), because R1 draws the placement fields that slice contributed.
  Design approved as `docs/reader-rebuild-design.md`; ADR-0014 drafted for the R2–R4
  schema. Scope confirmed with the owner in four decisions: hybrid toolbar,
  shelf as paper's home, progress-rail idea dropped in favour of a contents
  list, edge arrow dropped.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/reader-rebuild-design.md` — the approved design this implements.
- `docs/adr/0014-reader-state.md` — the schema ADR for slices R2-R4 (Proposed).
- `docs/mockups/reader-lab.html` — the interaction reference, committed.
- `frontend/src/lib/reader/` — settings, groups, camera, desk, contents, Reader,
  PlacedSheet, ReaderToolbar, and their tests.
- Branch `feat/reader-shell`, commit 0b53bc9.
- Carried in this commit because R1 cannot build without them: `lib/layout/page.ts`
  and the `types.ts` placement fields, which are TASK-DK0021's frontend layer.
  TASK-DK0021's backend half (read API, schemas, OpenAPI) is still uncommitted in
  the working tree and belongs to that task.

## Claims
- The reader draws the frozen grid: `PlacedSheet` renders `gridStyle(placement)`,
  prints `partBlocks` only, and draws the nameplate as a grid item spanning
  `mastheadRows`, so it repeats no constant the composer owns (server-render test).
- Movement is spatial and cannot strand the reader: `stepTarget` prefers the
  cost-scored neighbour and falls through to reading order (7 tests).
- Zoom out cannot leave the page: `clampZoom` floors at the fit and `settle`
  snaps back under it (4 tests).
- A spread lights both its letters: `lettersOf(['B1','C1'])` is `['B','C']` (3 tests).
- The edition still reads with no JavaScript: `Reader` server-renders
  `EditionPage` and a render test asserts every headline is in the HTML.
- `npx vitest run`: 245 passed. `npx svelte-check`: 0 errors, 0 warnings.
- Browser-verified against a sample paper with placements, headless Chromium at
  1440x900, zero console errors: the shelf frames all five sheets (0.202), the
  first group is `A1-A2` at 0.630 and lights `A` only, `B1-C1` lights both `B`
  and `C` (the reported bug), a click on a sheet enters its group, a tab jumps to
  its section, stepping past the last group goes to the shelf, an arrow at the
  end of a row falls through in reading order, zoom reaches 1.231 and floors at
  0.630 without leaving the page, a page step keeps the zoom (sticky), one-page
  mode steps `B1` to `D1`, magazine flips `B1-C1` to `D1`, and the contents list
  lists 14 entries.
- Known visual gap, not a defect: a two-column desk of five sheets is tall, so
  the shelf frames the paper in the middle of a wide screen instead of filling
  it. A shelf-only wider grid is the obvious fix and is left for the next slice
  so the reading space and the arrows keep the two-column geometry.
- NOT claimed: slices R2-R4 (sticky settings in the database, the article
  reader with highlights and notes, read state and resume).
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW
- **Next action:** slice R2 (`reader_prefs`, so settings follow the reader
  across devices), then R3 (the article reader).
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
