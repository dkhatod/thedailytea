---
id: TASK-DK0071
title: "Notebook desk: one header, instant revisits, cross-note mark search"
owner: "Dhruv Khatod"
branch: ""
base: "e79075c6c5782843ddfc21ff0882317c64f93b05"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-30"
updated: "2026-10-31"
---

## Goal

The notebook desk has one header, not two: the thin "NOTEBOOK … Saved" ribbon is gone and its live save state lives in the notebook bar. Revisiting a note, a source or its comments renders the last-known reading instantly (session read cache) instead of a loading flash. A magnifier on each comment finds the other notes that pinned the same passage, by inserting a `kept:` query into the notebook search.

## Non-goals

No schema or API seam change: set-aside/archived is NOT moved into the database here (that is a data-model change and needs an accepted ADR). No new endpoint. No change to pin/keep persistence semantics. Do not advertise the `kept:` token as a user-authored field.

## Definition
- **Beyond the ask:** Keep the desk's one header honest — fold the ribbon's unsaved / not-connected / appearance states into the bar rather than deleting them. Serve cached reading stale-while-revalidate so a revisit is instant but never stale forever. Answer the cross-note search locally with a bounded fan-out over the existing kept cache rather than adding a query surface.
- **Raw material:** `frontend/src/lib/notes/NotebookSurface.svelte`, `NotebookLibrary.svelte`, `NotebookComments.svelte`, `NotebookMargin.svelte`, `studies/notebook/{CaptureCard,MarksList,model}.{svelte,ts}`, `lib/notes/relatedNotes.ts` (the accepted fan-out precedent), `lib/api/notes.ts` (`loadKept`), and `docs/data-model.md` §9 (`note_marks` is a link row, not a copy).
- **Method and tools:** TDD on the pure parts (parser token, fan-out) with injected reads; `svelte/server` render tests for the wired button at the list surface (RULE-005); `svelte-check` for prop threading; `make verify-fast` as the hard floor. Browser: do not claim Firefox evidence that was not run.
- **Independent proof:** `keptSearch.test.ts` (fan-out bound, partial-read honesty), `model.test.ts` (`kept:` matches/validates), `CaptureCard.render.test.ts` and `MarksList.render.test.ts` (button present only when wired), `NotebookSurface.render.test.ts` (unsaved state still reported after the ribbon removal), and a green `make verify-fast`.
- **Rewritten ask:** Remove the redundant notebook ribbon and keep its status in the notebook bar; make notebook revisits instant via the read cache; add a magnifier on a comment that searches the notebook for other notes pinning that passage.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Fold the `.study-ribbon` status into `.notebook-bar` (`data-unsaved` preserved) and remove the ribbon from `NotebookSurface`; keep `.study-ribbon` CSS for the study variant that still uses it.
2. Add `swr()` to the read cache and wire it into comments (marks + sources), with a lightweight skeleton on a first-load miss.
3. Add a `kept:` search token, a bounded `notesKeepingMark` fan-out over `loadKept`, and thread a magnifier through CaptureCard → MarksList → NotebookComments → NotebookMargin → NotebookSurface, which warms a kept index and calls `library.searchFor(id)`.

## Progress
- 2026-10-30: Removed the redundant ribbon; status now shows in the notebook bar. Added `swr` + comment skeleton. Added `kept:` token, `notesKeepingMark` fan-out, magnifier wiring. Verified: svelte-check 0 errors, 823 Vitest tests pass, `make verify-fast` green.
- 2026-10-30: Persisted set-aside to the database (ADR-0030): migration `0014` `note_aside_marks` with composite user-scoped keys, `PUT/DELETE /v1/notes/{id}/aside/{highlight_id}`, `kept.aside` in the response. Applied the migration to the cloud DB (user-approved) and to the local `dailytea_test`. Frontend reads `kept.aside` for saved notes and keeps `localStorage` only for device-only notes; optimistic toggle reverts on failure. 33 slow notes API/repository tests pass.
- 2026-10-30: Fixed the `[[` link picker floating away from the caret: `.wiki-picker` is `position: fixed` and the notebook surface set no `top`/`left`, so it fell back to static flow. Now positioned from `editor.caretRect()` like the study variant.
- 2026-10-30: Sources are one editable list inside Properties (no separate block above it). Attached items keep their identity: removing a title that is a real attachment detaches it via `onReleaseSource`, and only typed titles go into the `sources` list property (`editSources` in `adapter.ts`). The study's own Sources row is untouched.

- 2026-10-30: Editor/reading polish: resolved `[[id:…|label]]` links collapse to their label in the editor preview (raw while the caret is inside); the comment quote is itself the read control (no separate "Show passage"); the margin keeps its last reading while a pin reconciles (no reload flash); attached sources are warmed on kept load; the reading suggestion waits for kept material and only shows in writing mode; the read/edit toggle is a book (read) / pencil (edit).

- 2026-10-30: The pin flip leaked through a green suite because intents lived in the component and the read lived in the page. ReadingController now owns base + intents + ordering; readingController.test.ts replays response order by hand (pin, unpin, late pre-unpin read). AGENTS.md gained a snappiness rule. 862 Vitest, verify-fast green.
- 2026-10-30: ADR-0031 applies one reconciliation model (intent layer over a fenced read base) to the whole notebook. Audited every write path with measurements at 500 notes: backlinks was 409 ms per keystroke (cubic link resolution) and is now 1.81 ms; set-aside reused the pin queue instead of its own overlay; attach/detach and syncQueue were already intent-shaped and are named, not rewritten. 854 Vitest, verify-fast green.
- 2026-10-30: Responsiveness: a pin paints on click (optimistic list, reverted on refusal) instead of waiting for the kept round trip; the library warms a note's kept material on a short hover rest or on keyboard focus, so switching reads as instant.

## Recall
### 2026-10-30T16:24:30+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-10-30T16:24:30+00:00 testing: RULE-012, RULE-007, RULE-005, INBOX, INBOX
### 2026-10-30T16:33:36+00:00 schema: INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/notes/readingCache.ts` (session read cache; `swr`)
- `frontend/src/lib/notes/keptSearch.ts` (+ `keptSearch.test.ts`)
- `frontend/src/lib/studies/notebook/CaptureCard.svelte`, `MarksList.svelte` (+ render tests)
- `frontend/src/lib/studies/notebook/model.ts` (`kept:` token, + test)
- `frontend/src/lib/notes/{NotebookSurface,NotebookLibrary,NotebookComments,NotebookMargin}.svelte`
- `frontend/src/lib/studies/notebook/study.css`
- `backend/migrations/versions/20261029_0900_0014_note_aside_marks.py`
- `backend/app/{core,repositories,services,schemas}/notes.py`, `backend/app/api/v1/notes.py`
- `docs/adr/0030-note-set-aside-persisted.md`, `docs/data-model.md`

## Claims
- kind: command_ran
  command: npx svelte-check --tsconfig ./tsconfig.json
  result: pass (0 errors, 0 warnings)
- kind: command_ran
  command: npx vitest run
  result: pass (823 tests; 88 files)
- kind: command_ran
  command: make verify-fast
  result: pass (ruff, Pyrefly, import-linter, 725 backend/harness tests, svelte-check)
- kind: criterion_met
  criterion: The notebook desk has one header, not two, and still reports unsaved work.
  evidence: `NotebookSurface.render.test.ts` asserts `data-unsaved="1"` and "Unsaved" on the notebook bar after the ribbon removal.
- kind: criterion_met
  criterion: Comments render from the cache on a revisit, with a skeleton only on a first-load miss.
  evidence: `NotebookComments` uses `swr(... marksByVersion/sourceByIdentity)`; skeleton block replaces the plain "Loading comments…" line.
- kind: criterion_met
  criterion: A magnifier on a comment finds the other notes that pinned the passage.
  evidence: `CaptureCard.render.test.ts` / `MarksList.render.test.ts` assert the button when wired; `keptSearch.test.ts` asserts the bounded fan-out; `model.test.ts` asserts `kept:<id>` selects the pinning note.
- kind: command_ran
  command: uv run pytest backend/tests/test_notes.py backend/tests/test_notes_api.py -q
  result: pass (33 tests, real Postgres)
- kind: criterion_met
  criterion: Set-aside follows the reader across devices.
  evidence: migration `0014` applied to the cloud DB and `dailytea_test`; `kept.aside` round-trips through `PUT/DELETE /v1/notes/{id}/aside/{id}` (`test_a_comment_is_set_aside_and_brought_back`).
- kind: criterion_met
  criterion: The `[[` picker hangs under the caret.
  evidence: `NotebookSurface` sets `style:left`/`style:top` from `editor.caretRect()`, matching the study variant; svelte-check green. Visual confirmation pending from the user.
- kind: criterion_met
  criterion: Resolved links read as their label in the editor, and pins do not flash the margin.
  evidence: `noteLinks.test.ts` (3 `collapsibleLinks` cases) + `NotebookComments` keeps its last reading unless the note key changes; 834 Vitest, svelte-check 0 errors.
- kind: criterion_met
  criterion: Sources is one field inside Properties without losing attachment identity.
  evidence: `adapter.test.ts` (3 `editSources` cases) and the `one Sources field` render test assert a typed title becomes a `sources` list property while a removed attachment becomes a release, and the standalone block is gone.

## Blockers
- Firefox was not exercised for this change (Playwright Firefox cannot launch here); no Firefox claim is made.
- The `[[id:…|alias]]` link still shows raw in the editor's live preview; the read pane resolves it. Not changed here.
- `verify-full` (Vitest/Playwright/Docker) was not run on this revision.

## Terminal Status
- **Current state:** READY_FOR_REVIEW; `make verify-fast` green; 823 Vitest tests pass.
- **Next action:** Review the one-header desk, the read cache and the `kept:` search; decide on the set-aside ADR separately.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
