---
id: TASK-DK0022
title: "Reader slice R1: the shell replaces the column"
owner: "Dhruv Khatod"
branch: "feat/reader-shell"
base: "1bf21b9c5bfaf42f70a42a59da2c4710bccd9e3d"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0021"]        # e.g. ["TASK-041"]
created: "2026-10-18"
updated: "2026-10-18"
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
- **Raw material:** `docs/reader-design.md` (the approved design),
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
- 2026-10-18: branch `feat/reader-shell` cut from `feat/renderer-placement`
  (1bf21b9), because R1 draws the placement fields that slice contributed.
  Design approved as `docs/reader-design.md`; ADR-0014 drafted for the R2–R4
  schema. Scope confirmed with the owner in four decisions: hybrid toolbar,
  shelf as paper's home, progress-rail idea dropped in favour of a contents
  list, edge arrow dropped.

## Recall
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
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
