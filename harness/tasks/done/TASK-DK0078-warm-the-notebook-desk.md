---
id: TASK-DK0078
title: "Warm the notebook desk and tidy the reader"
owner: "Dhruv Khatod"
branch: ""
base: "24b694c0a17148f0a298b9d6fb9907fb065493ac"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-31"
updated: "2026-10-31"
---

## Goal

The notebook stops reading as a blank app shell and the reader stops fighting the
writer. Done means: the library collapses with a minus to a tab on the left edge;
the empty desk greets, centres, and offers a way in; the reader's settings share
the notebook's paper; appearance is chosen by colour in both surfaces; a comment
made while reading lands instantly and leaves the reader where they were; and a
selected passage offers four highlight inks plus a comment control.

## Non-goals

- No tab arbitration across browser tabs: the desk's "empty tab" state is reached
  by a page with no note selected, not by claiming a lock between tabs.
- The right margin stays toggleable and remembers the reader's device geometry.
- No new dependencies, no animation library, no change to the paper (newspaper)
  surfaces outside the reader settings they already own.
- The study (`routes/studies/notebook`) keeps its own desk markup.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** keep keyboard and touch parity for every control that
  changes (the library is no longer in the top bar, so the edge tab must be a real
  button with a name; swatches need labels for screen readers; the composer's
  smaller buttons keep 25px targets and the touch rows keep 44px). Also fix the
  two things that make the desktop feel slow rather than pretty: the comment now
  appears before the write finishes, and nothing steals scroll or focus.
- **Raw material:** `lib/notes/NotebookSurface.svelte` (bar, workspace grid, the
  old "Nothing open" block), `lib/notes/NotebookLibrary.svelte` (panel heading),
  `lib/studies/notebook/study.css` (tokens, grid, `.start-writing`),
  `lib/notes/NotebookAppearance.svelte`, `lib/reader/ReaderSettings.svelte`,
  `lib/reader/ArticleReader.svelte` (selection toolbar, composer, appearance
  popover), `lib/studies/notebook/SourceReader.svelte` + `lib/notes/NotebookSource.svelte`
  (comment save path), `frontend/AGENTS.md`, `docs/ARCHITECTURE.md` §1.
- **Method and tools:** Svelte 5 edits checked by svelte-autofixer and
  svelte-check; Playwright notebook + reader e2e for the interactive claims;
  screenshots of each new state read back before claiming polish; Vitest for the
  render contracts; `make verify-fast` as the hard floor.
- **Independent proof:** the checked-in e2e suites (175 cases across notebook and
  reader) plus `make verify-fast`; and a captured screenshot of the desk, the
  spine and the settings panels, since "cozy" is not testable by assertion.
- **Rewritten ask:** In the notebook, collapse the library with a minus into a
  named tab at the bottom-left edge and drop its top-bar toggle; give the empty
  desk a time-of-day greeting, a centred layout, one primary action, recent notes
  when they exist and shortcut hints when they do not; keep the right margin
  toggleable and open by default. In the reader, restyle the settings sheet to the
  notebook's paper, replace the article's "Aa" with a gear, and turn the notebook's
  theme/accent rows into colour swatches. Make a save feel instant: the comment
  shows before the round trip, the composer closes at once, and neither focus nor
  scrolling moves the reader. Shrink the composer's Cancel/Save controls. Replace
  the single "Highlight" button with four inks and a comment control.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `NotebookLibrary` + `NotebookSurface` + `study.css`: minus collapses the panel;
   a fixed left-edge tab (`aria-label="Notes library"`) reopens it; drop the bar
   toggle; update the e2e that used the bar control to the panel/tab pair.
2. `NotebookSurface`: a centred desk (greeting by the hour, one line, `Start a
   note`, recent notes or ⌘K/⌘N hints) with its own styles.
3. `NotebookAppearance`: theme and accent as labelled colour swatches.
4. `ReaderSettings`: the notebook paper palette; `ArticleReader`: gear instead of
   "Aa" for reading appearance.
5. `ArticleReader` selection toolbar: four inks + a comment control, `MarkColour`
   typed in `marks.ts`.
6. Comment save: optimistic row in `NotebookSource.create` (survives a reload of
   the same source), composer closes at once in `SourceReader.saveComment`,
   `preventScroll` focus in `CommentCard`/`ArticleReader`, smaller composer
   buttons.
7. Verify: svelte-check, Vitest, notebook + reader e2e, `make verify-fast`,
   screenshots of the new states.

## Progress
- 2026-10-31: recalled the frontend domain (RULE-010 theme-token scope, RULE-009
  motion, plus the loading/a11y and cache captures). Asked the user two design
  questions: they chose a slim vertical spine for the collapsed library, and a
  desk that greets new readers with shortcuts while returning writers resume.
- 2026-10-31: the user dropped the note count from the spine ("it becomes too
  much"); the tab is now the stack icon plus a vertical "All notes", 103x24.
- 2026-10-31: implemented all seven plan steps. Three findings worth writing down:
  (a) a class named `collapse` collided with Tailwind's `.collapse {visibility:
  collapse}` utility, which removed the new minus button from the accessibility
  tree and made Playwright's role queries miss it; (b) the desk's second
  "New note" control broke `getByRole('button', { name: 'New note' })` because
  role names match on substrings, so it is labelled "Start a note"; (c) the
  optimistic comment must survive a reload of the same source, so provisional
  `pending-*` rows are exempt from the reload's drop list.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/notes/NotebookSurface.svelte` — spine, desk, no bar toggle
- `frontend/src/lib/notes/NotebookLibrary.svelte` — minus collapse
- `frontend/src/lib/studies/notebook/study.css` — `.library-spine`
- `frontend/src/lib/notes/NotebookAppearance.svelte` — colour swatches
- `frontend/src/lib/reader/ReaderSettings.svelte` — notebook paper palette
- `frontend/src/lib/reader/ArticleReader.svelte` — gear, four-ink toolbar,
  smaller composer controls, `preventScroll`
- `frontend/src/lib/reader/marks.ts` — `MarkColour`
- `frontend/src/lib/reader/CommentCard.svelte` — `preventScroll` focus
- `frontend/src/lib/studies/notebook/SourceReader.svelte` — instant save
- `frontend/src/lib/notes/NotebookSource.svelte` — optimistic comment
- `frontend/tests/notebook.e2e.ts` — panel/tab helpers, new save contract
- Screenshots: `harness-local/scratch/desk-empty.png`, `desk-spine.png`,
  `appearance-swatches.png`, `reader-selection.png`, `reader-settings.png`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: command_ran
  command: cd frontend && npx playwright test tests/notebook.e2e.ts tests/reader.e2e.ts
  result: pass — 175 tests, Chromium. Gecko not run: no motion work in this change.
- kind: command_ran
  command: cd frontend && npx vitest run src/lib
  result: pass — 78 files, 728 tests
- kind: criterion_met
  criterion: The library collapses with a minus to a tab on the left edge
  evidence: `.library-spine` (aria-label "Notes library") at bottom-left, 103x24 — icon plus vertical label, no count — screenshot desk-spine.png
- kind: criterion_met
  criterion: The empty desk greets, centres and offers a way in
  evidence: desk-empty.png — greeting, "A quiet desk", one primary action, ⌘K/⌘N hints; recent notes when any exist
- kind: criterion_met
  criterion: Reader settings share the notebook's paper
  evidence: reader-settings.png — `--n-*` tokens with fallbacks, no dark glass
- kind: criterion_met
  criterion: Appearance is chosen by colour in both surfaces
  evidence: appearance-swatches.png + reader-settings.png swatch rows; labels kept as aria-label/title
- kind: criterion_met
  criterion: A comment lands instantly and keeps the reader's place
  evidence: optimistic row in NotebookSource.create; notebook e2e "a new source comment saved after reopening does not duplicate"; `preventScroll` focus; no editor opens on save
- kind: criterion_met
  criterion: A selected passage offers four inks plus a comment control
  evidence: reader-selection.png; `MarkColour` in marks.ts; toolbar `aria-label="Selected passage"`

## Blockers
- none. Open product question (not a blocker): opening the notebook still selects
  the newest note, so a returning reader never sees the desk. Making a new browser
  tab start empty needs cross-tab arbitration, which is deliberately out of scope.

## Terminal Status
- **Current state:** READY_FOR_REVIEW
- **Next action:** review the desk/spine layout and the optimistic comment path
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
