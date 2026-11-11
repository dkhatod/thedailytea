---
id: TASK-DK0074
title: "Slim the notebook desk UI"
owner: "Dhruv Khatod"
branch: ""
base: "0485d9b3b7ef16d2dbb8dfa8beeee1201703e7bd"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-30"
updated: "2026-10-31"
---

## Goal

The notebook desk sheds four pieces of clutter and gains a full-size source read:
(1) the right margin's "Add source" text button is replaced by a + icon button
right-aligned in the "Attached articles" row, which is always shown in the
Sources tab; (2) the ⋯ actions button on each library row is removed (the
right-click context menu remains); (3) the "N comments" total line at the top of
the Comments tab is removed; (4) the count next to "All notes" is removed (the
"N of M" line below the search remains); (5) expanding an attached article takes
over the whole margin at full height instead of a 460px card.

## Non-goals

- The study notebook (routes/studies/notebook) keeps its own Add source /
  comments-count UI untouched.
- The Sources property row beside the writing ("Add source…" / TokenField) stays.
- No changes to the right-click note-actions menu itself or its items.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** removing the ⋯ button deletes the only keyboard route to
  the note-actions menu — keep the right-click menu, update every e2e that used
  the button to right-click the row, and surface the keyboard tradeoff to the
  user. Also move the "Attached articles" heading out of the source list section
  so the + survives the empty state, without breaking the e2e region (the
  Attached articles region exists iff sources exist).
- **Raw material:** `lib/notes/NotebookMargin.svelte` (sources tab),
  `lib/notes/NotebookLibrary.svelte` (h2 span, ⋯ button, padding),
  `lib/notes/NotebookComments.svelte` (comments-count line),
  `lib/notes/NotebookSurface.svelte` (menuKey prop), and
  `frontend/tests/notebook.e2e.ts` (Add source clicks, Actions-for-* clicks,
  `.comments-count` assertion, keyboard/touch menu tests).
- **Method and tools:** Svelte 5 edits; svelte-autofixer per skill; Vitest render
  tests; Playwright notebook e2e (Chromium) for the interactive claims;
  `make verify-fast` as the hard floor.
- **Independent proof:** `make verify-fast` (ruff, Pyrefly, import-linter,
  fast tests, svelte-check) plus the notebook e2e suite run locally; render
  tests pin the removed strings absent.
- **Rewritten ask:** In `lib/notes`, remove the margin's Add source text button,
  the library's ⋯ button, the comments-count line, and the All-notes count;
  add a + icon button right-aligned in an always-present "Attached articles"
  row in the Sources tab; make expanding an attached article render the reader
  full-height over the margin (Back returns to the list). Keep keyboard,
  touch, focus, and reduced-motion behaviour; update the e2e that exercised
  the removed controls.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `NotebookMargin.svelte`: replace the add-source button with a + icon in an
   always-present "Attached articles" head row; render the expanded attached
   article as a full-height `source-navigation-host` takeover (branch before
   the list); drop the 460px `source-inline-host`.
2. `NotebookLibrary.svelte` + `NotebookSurface.svelte`: remove the ⋯ button,
   the `menuKey` prop, and the All-notes count span; rebalance row padding.
3. `NotebookComments.svelte`: drop the comments-count line and its now-unused
   `count`/`incomplete` derivations; keep the failures/retry block.
4. Update `frontend/tests/notebook.e2e.ts`: right-click the row instead of the
   ⋯ button (5 spots + keyboard + touch tests), replace the `.comments-count`
   assertion, confirm the Add source clicks land on the new + (same accessible
   name).
5. Run `make verify-fast` and the notebook e2e; iterate; capture + gate.

## Progress
- 2026-10-30: recalled frontend domain (RULE-010, RULE-009, ordering/ownership
  inbox captures). Confirmed with the user: expanded article takes over the pane;
  the Attached articles row (with +) is always present in the Sources tab.
- 2026-10-30: user asked to clear every failing notebook e2e, not only regressions
  (27 were red before this task). Diagnosis, with the user deciding each
  contested behaviour:
  - The stand-in API was stale in a reused Playwright webServer, so `/aside`
    returned 404 and the whole Comments/set-aside cluster failed on a test
    double, not on app code. Added the endpoint and `aside` to `/kept`.
  - Reading failures: an aria-hidden skeleton had replaced the loading caption
    (a11y regression) -> kept the skeleton, added a visually-hidden role=status;
    a transient notice replaced the comment list -> a refused pin now leaves the
    comments on screen; a failed re-read with cached material stays silent ->
    now reported (user decision: always report).
  - Stale locators and syntax assertions: `[[id:…|Title]]` -> title-first links
    (documented in noteLinks.ts); a test double-click expected a disabled pin
    button, but ADR-0031's queue keeps it usable and coalesces (assert aria-busy
    instead); "Show passage" was replaced by the quote itself; bare highlights
    are kept material, not comments (test narrowed to that claim).
  - Real bugs found and fixed: `readingCache.invalidate()` used unprefixed keys
    and never invalidated, so an edited comment showed its old text; a rename
    retargeted references only when zero notes had the old title (computed after
    the edit), so links never followed a rename.
  - Ordering flake: notes are ordered by millisecond edit time; the test now
    leaves a gap so the destination note is unread and its loading state real.
- 2026-10-30: user asked for reader-mode comment cards to stop repeating the
  passage. The quote is gone from CommentCard (both reader hosts); the notebook
  margin keeps it, because there the article is not on screen. A reveal is now
  keyed by the passage range, so two comments on the same words light up
  together (`SourceReader`, `ArticleReader`).

## Recall

### frontend (2026-10-30)
Recalled RULE-010 (theme tokens scoped per region), RULE-009 (Gecko motion),
and inbox captures on single-owner async state and replay-test honesty
(ordering). These are layout edits in one component tree; ownership of the
expanded/reading states stays in NotebookMargin (one owner for the tab's
source state).

## Artifacts
- `frontend/src/lib/notes/NotebookMargin.svelte` — + in the Attached articles
  row, full-height source takeover, skeleton + sr-only loading status, notices
  no longer hide the reading
- `frontend/src/lib/notes/NotebookLibrary.svelte`, `NotebookSurface.svelte` —
  ⋯ button and All-notes count removed, `menuKey` dropped
- `frontend/src/lib/notes/NotebookComments.svelte` — comments-count line removed
- `frontend/src/lib/reader/CommentCard.svelte` — quote removed (comment only)
- `frontend/src/lib/studies/notebook/SourceReader.svelte`,
  `frontend/src/lib/reader/ArticleReader.svelte` — range-keyed comment reveal
- `frontend/src/lib/notes/NotebookSource.svelte`, `readingCache.ts` — cache
  invalidation after an annotation mutation
- `frontend/src/routes/notes/+page.svelte` — rename decides "sole owner" before
  the edit
- `frontend/tests/fake-api.mjs` — `/v1/notes/{id}/aside/{highlight_id}` and
  `aside` in `/kept`
- `frontend/tests/notebook.e2e.ts` — 27 stale/failing cases repaired
- `frontend/src/lib/reader/commentCard.render.test.ts` — pins the card's new
  contract (no second copy of the passage)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass (ruff, Pyrefly, import-linter, 747 backend+harness tests, svelte-check 0 errors)
- kind: command_ran
  command: cd frontend && npx playwright test tests/notebook.e2e.ts tests/reader.e2e.ts
  result: pass — 175 passed (135 notebook + 40 reader), Chromium. Gecko not run for this change (no motion work).
- kind: command_ran
  command: cd frontend && npx vitest run src/lib/reader src/lib/notes src/lib/studies
  result: pass — 408 tests
- kind: criterion_met
  criterion: The right margin's Add source text button is replaced by a + icon
  evidence: `.attached-head` + `aria-label="Add source"` in NotebookMargin; e2e "saved reading discovery" drives it
- kind: criterion_met
  criterion: Expanding an attached article takes the whole margin at full height
  evidence: `.source-navigation-host` branch before the list; e2e "uses inherited appearance and fits desktop and narrow screens"
- kind: criterion_met
  criterion: Library row ⋯, comments count and All-notes count are gone
  evidence: NotebookLibrary/NotebookSurface/NotebookComments diffs; right-click menu retained
- kind: criterion_met
  criterion: Every previously failing notebook e2e passes
  evidence: baseline 27 failing -> 0 failing in the same suite
- kind: criterion_met
  criterion: Reader-mode comment cards show the comment, not the passage
  evidence: commentCard.render.test.ts asserts the quote control is absent; reader e2e 40 passed
- kind: criterion_met
  criterion: Two comments on the same passage are both reachable from those words
  evidence: SourceReader/ArticleReader reveal by range (`sharesRange`, `onActiveRange`)

## Blockers
- none. One open product question for later: the margin's "Pinned for this note"
  lists a pinned bare highlight (kept material, no comment), while the article's
  comment group excludes it. Tests now state the current behaviour; narrowing it
  would need a decision.

## Terminal Status
- **Current state:** READY_FOR_REVIEW
- **Next action:** human review of the desk changes and the two cache/rename bug fixes
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
