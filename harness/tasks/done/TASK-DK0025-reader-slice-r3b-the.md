---
id: TASK-DK0025
title: "Reader slice R3b: the article reader and its marks"
owner: "Dhruv Khatod"
branch: "feat/reader-shell"
base: "e664aca41e476ae9fdf316e4564a35537778001d"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0024"]        # e.g. ["TASK-041"]
created: "2026-10-18"
updated: "2026-10-31"
---

## Goal

A headline opens a distraction-free article surface: the item's own text drawn
block by block, A−/A+ sharing the paper's text size, a selection offered as a
mark with four colours, notes added and edited on a mark, marks removable, and
`Esc` returning to the exact page. Marks are drawn by splitting one string into
runs, never by re-parsing HTML.

## Non-goals

- No read state or resume: R4.
- No cross-block selection. A mark is one body block (ADR-0014); a selection
  spanning two blocks offers nothing rather than a wrong range.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** fix the layer under the overlay before drawing it. The
  hand-written DTO mirror and `toEdition` mapped no placement, no version id and
  no page grid, so the camera could only ever have worked on the sample paper and
  no mark could be anchored to anything. Also draw the article's blocks where the
  offsets were measured, instead of reusing the item renderers, because a mark is
  anchored to a stored block index.
- **Raw material:** `docs/reader-rebuild-design.md` §7, ADR-0014 (why a block index),
  `backend/app/schemas/editions.py` for the real field names,
  `frontend/src/lib/api/editions.ts` (the DTO mirror that had to catch up), and
  `docs/mockups/reader-lab.html` for the overlay's tone.
- **Method and tools:** `marks.ts` written test-first (8 cases, one of which
  caught a real error: a range past the end must be dropped, not clamped);
  `adapt.test.ts` gained 5 cases for the placement, version id and grid mapping;
  Svelte 5 runes; a `selectionchange` listener rather than a mouse handler on a
  static element; Playwright for the browser attempt.
- **Independent proof:** 262 Vitest cases and `svelte-check` 0 errors; the
  overlay opened in Chromium on a click; `make verify-fast`.
- **Rewritten ask:** open an article from its headline and let the reader mark
  text and write notes, on top of a DTO layer that actually carries the page.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `marks.ts` + tests (segment, overlap, out-of-range).
2. `adapt.ts` + DTO: placement, `item_version_id`, `page_count`, `geometry`,
   `type_spec`, with tests.
3. `/api/highlights/[versionId]` proxy (GET/POST/PATCH/DELETE) forwarding the
   session cookie.
4. `ArticleReader.svelte`, and the reader's headline-click routing and Esc order.

## Progress
- 2026-10-18: `marks.ts` written first; the out-of-range case failed and the
  implementation was wrong, not the test. A stored range that now runs past the
  text means the text changed, so clamping would highlight the wrong words.
- 2026-10-18: found that `toEdition` mapped none of the placement fields, so the
  reader could only ever draw the sample paper. Mapped them, with 5 tests
  including "a row with no page is unplaced, not page empty string".
- 2026-10-18: moved the selection listener from `mouseup` on a div to
  `selectionchange` on the document: the a11y rule was right, and keyboard
  selection now works too.
- 2026-10-18: browser verification is PARTIAL. The overlay opened on a click in
  Chromium; the rest of the script then failed on its own assumption (it looked
  for sheets after the overlay had replaced them), so text size, the selection
  offer and Esc-close are unverified in a browser. The highlight POST is covered
  by pytest, not by a browser round trip.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Claims
- A mark is drawn by splitting one block string into runs; overlapping marks keep
  the first so text is never printed twice (8 tests).
- A range that no longer fits the text is dropped rather than clamped (test).
- The DTO and adapter now carry placement, version id, page count, geometry and
  type spec, so a real API edition draws the frozen page (5 tests).
- The overlay opens from a headline only; a body click still enters the page
  (verified in Chromium for the open; the body-click branch by the same routing
  code, unverified in the browser after a script fault).
- 262 Vitest cases and `svelte-check` 0 errors.
- NOT claimed: text size, selection-to-mark, note save, delete and Esc-close
  verified in a browser; a POST round trip to the API from the browser.
- NOT claimed: R4 (read state, unread marks, resume). Not started.

## Artifacts
- `frontend/src/lib/reader/marks.ts`, `marks.test.ts`
- `frontend/src/lib/reader/ArticleReader.svelte`
- `frontend/src/routes/api/highlights/[versionId]/+server.ts`
- `frontend/src/lib/layout/adapt.ts`, `adapt.test.ts`, `types.ts`,
  `frontend/src/lib/api/editions.ts`, `Reader.svelte`, `PlacedSheet.svelte`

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
- **Current state:** READY_FOR_REVIEW
- **Next action:** R4: `item_reads`, unread marks in the contents list, and resume
  at the first unread group.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
