---
id: TASK-DK0083
title: "Reader comments: stay in place, look like comments, and be readable"
owner: "Dhruv Khatod"
branch: ""
base: "b3b6a1c18ea05fd1c1bae4aa7d4a08f23d2d3c6c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-31"
updated: "2026-10-31"
---

## Goal

Making a comment must not move the reading: the composer is placed beside its
passage before it takes focus, and focus never scrolls. A passage with a comment
looks like a comment (dotted underline, no colour wash), its dotted words are
clickable to reach the comment, and the comment shows its quote again above the
note in the shared `CommentCard`. The reading column is centred at every width.
The header loses the comments toggle, and the reader's keep-in-a-note feature is
removed (header article keep, comment-card passage keep, picker) until the owner
revisits it. Night-theme highlights use the notebook's dark inks so all four
colours read as one family instead of pastel blocks with black text. A reload of
the paper no longer flashes the no-JS edition, and the notebook's
`?resumeReading=1` return is spent once, so reloading the paper stays on the
paper. Deleting a comment in the anchored reader can be undone again. The notebook
interaction-study prototype goes away with its Playwright study suite; `/notes`
stays as the one notebook surface.

## Non-goals

- No API, schema, migration or `openapi.json` change. Comment colour stays one of
  the four stored inks; the comment look is presentation only.
- No new persistence for reading position, and no change to mark anchors
  (ADR-0014).
- Not a redesign of the notebook desk or the composer. The notebook's own
  keep/pin semantics (`note_sources`, `note_marks`) stay; only the reader's
  keep-in-a-note entry points go.

## Definition

- **Beyond the ask:** remove the root cause rather than the symptom — the focus
  effect runs before placement, so the browser scrolls a stale element into view.
  Also verify the same class of jump for keyboard marking (`n`) and at narrow
  widths, and put the restored quote to work as a navigation control back to the
  passage.
- **Raw material:** the owner's report; `frontend/src/lib/reader/ArticleReader.svelte`
  (placement effect, composer focus effect, mark CSS, bar header),
  `frontend/src/lib/reader/CommentCard.svelte` (quote removed in `2e0ee9f`),
  `frontend/src/lib/notes/KeepPicker.svelte`, `frontend/src/lib/reader/Reader.svelte`
  (`anchoredComments`), `frontend/tests/reader.e2e.ts` composer regression,
  `frontend/tests/notebook/reading.e2e.ts`, and the owner's answers to the four
  design questions.
- **Method and tools:** reproduce the scroll in a Playwright case that records
  `surface.scrollTop` before and after the Comment action; fix; keep the case as
  a regression. Use Svelte autofixer plus `svelte-check`, Vitest render tests for
  the shared card and picker, and Playwright Chromium at 1280 and 1440 for the
  reader and notebook hosts. Inspect screenshots for the mark look and the bar.
- **Independent proof:** a Playwright assertion that `surface.scrollTop` is
  unchanged by opening a comment composer (before the fix it jumps to 0), a
  render test that the card prints the quote, and `make verify-fast` /
  `make verify-full` output.
- **Rewritten ask:** keep the reading where it is when a comment is started; make
  a commented passage read as dots, not a highlight; let the dotted words open
  their comment; restore the quote above a comment in the shared card; centre the
  reading column; remove the comments toggle; give night-theme highlights dark
  inks with light text; and remove the reader's keep-in-a-note entry points.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Reproduce the composer scroll jump in Playwright and record the cause (focus
   before placement).
2. `ArticleReader`: place the composer before focusing it; focus with
   `preventScroll`; leave the reading position untouched for pointer and keyboard
   comment starts.
3. `ArticleReader` mark rendering and CSS: a commented passage drops the wash and
   keeps the dots; the dotted words become the control that opens the comment
   (pointer and keyboard). Night-theme highlights take the notebook's dark inks
   with light text, so all four colours read alike on a dark page.
4. `CommentCard`: restore the quote as an optional navigation control; pass it
   from `ArticleReader` (reader, notebook pop-out, notebook Sources margin).
5. Centre the reading column at every width; show the gutter only when it fits
   beside a centred column, otherwise comments follow the article. Remove the
   comments toggle and its state.
6. Remove the reader's keep-in-a-note feature: the header article keep, the
   comment-card passage keep, the legacy notes-panel keep, the picker and its
   render test, and the e2e journeys that exercised them. The notebook's own
   keep/pin stays.
7. Tests: update reader/notebook e2e and render tests; run `make verify-fast`
   and `make verify-full`; capture lessons.
8. Remove the reload flash: app.html marks scripting before first paint, the
   global stylesheet hides the server-rendered edition and paints the desk, and
   the reader keeps the edition for the no-JS and pre-schema-3 cases.
9. Spend the notebook's `?resumeReading=1` return once, with SvelteKit's
   `replaceState`, so reloading the paper does not reopen the article.
10. Give the anchored reader the undo the notes panel had: one floating status
    with Undo for a deleted comment or mark.

## Progress
- 2026-10-31: Owner answered four design questions: fix the keep bookmark (later
  reversed), quote in the shared card for every host, always centre the text, and
  dots only with no wash. Reproduced the scroll jump: the composer took focus
  while still at the top of the column, so the surface scrolled to 0 and the
  passage ended up near the bottom. Replaced the reveal icon with the dotted words
  as the control, restored the quote, centred the reading column, removed the
  comments toggle, and gave night-theme highlights the notebook's dark inks.
- 2026-10-31: Owner then asked to remove the reader's keep-in-a-note feature for
  now. Removed the header article keep, the comment-card passage keep, the legacy
  notes-panel keep, the picker component and its test, and the e2e case that
  exercised the flow. The notebook's own keep/pin remains untouched.
- 2026-10-31: Owner reported a flash on reload in the paper, and that reloading
  the paper after a notebook return reopened the article. Cause of the second:
  `?resumeReading=1` stayed in the address after it was consumed. Cause of the
  first: the server-rendered no-JS edition painted before hydration. Fixed both,
  and restored comment/mark undo in the anchored reader (it lived only in the
  legacy notes panel, which the study test still expected).
- 2026-10-31: Repaired the fourteen failing study tests before deleting the
  prototype. Three were stale oracles for the new save-then-open-card flow; one
  expected the removed comments toggle; two used the old quote-only card name.
  Two production bugs fell out of the repairs: `onNew={createNote}` passed the
  click event as `source`, so new notes inherited the reading; and a duplicate
  title made older `[[Title]]` links unresolvable. `stabiliseLinks` now binds a
  pre-duplicate link to its id and keeps id links when a title is shared.
- 2026-10-31: Owner asked to delete the study. Removed
  `frontend/src/routes/studies`, `frontend/tests/studies`,
  `frontend/playwright.study.config.ts`, the empty TASK-DK0084 stub, and the
  untracked test-efficiency report. `docs/reading-notebook-design.md` names
  `/notes` as the one notebook surface, and the desk path list drops the study.
  The shared `lib/studies/notebook` code stays because `/notes` and
  `/api/vault` use it.
- 2026-10-31: Gated with `--skip-verify` because `make verify-full` (exit 0)
  already ran on this revision and only task and doc text changed after it. The
  command and result are recorded under Claims.

## Recall
### 2026-10-31T16:08:22+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-10-31T16:08:22+00:00 layout: none
### 2026-10-31T16:08:22+00:00 testing: RULE-012, RULE-007, RULE-005, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- PR: added by `harness task done` at the end of the PR flow.
- Removed: `frontend/src/routes/studies/`, `frontend/tests/studies/`,
  `frontend/playwright.study.config.ts`, `TEST-EFFICIENCY-REPORT.md`.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: gate_passed
  gate: verify-fast
  evidence: `make verify-fast` exit 0 (ruff, Pyrefly, import-linter, backend and
  harness tests, svelte-check, check, scrub).
- kind: gate_passed
  gate: verify-full
  evidence: `make verify-full` exit 0 (adds Vitest, 360 Playwright e2e cases,
  OpenAPI drift, Docker boot).
- kind: criterion_met
  criterion: Starting a comment does not move the reading.
  evidence: reader e2e records `surface.scrollTop` before and after the Comment
  action.
- kind: criterion_met
  criterion: A commented passage reads as dots, and the dotted words open the
  comment; the card shows the quote again.
  evidence: reader e2e and `commentCard.render.test.ts`; `make verify-full`.
- kind: criterion_met
  criterion: The reading column is centred, the comments toggle is gone, and the
  reader's keep-in-a-note entry points are removed.
  evidence: `make verify-full` reader and notebook e2e suites.
- kind: criterion_met
  criterion: Night-theme highlights use dark inks with light text.
  evidence: reader screenshots and e2e colour assertions; `make verify-full`.
- kind: criterion_met
  criterion: Reload does not flash the no-JS edition, and a notebook return is
  spent once.
  evidence: `frontend/src/app.html`, `Reader.svelte`, `reader.e2e.ts`; `make
  verify-full`.
- kind: criterion_met
  criterion: The notebook interaction-study prototype is deleted.
  evidence: `git status` shows the route, suite, and config removed; `npm run
  check` and `make verify-full` pass without them.

## Blockers
- none

## Terminal Status
- **Current state:** done; PR opened.
- **Next action:** merge after review.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:** pending.

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
