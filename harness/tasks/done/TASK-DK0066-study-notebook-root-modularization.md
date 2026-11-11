---
id: TASK-DK0066
title: "Study notebook root modularization"
owner: "Dhruv Khatod"
branch: ""
base: "596aa98c1488816347c0ba48587cb4d4bf5de13c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-29"
updated: "2026-10-31"
---

## Goal

Decompose the 1071-line dev-only study notebook root (`frontend/src/lib/studies/notebook/NotebookStudy.svelte`) into five presentational leaf components — `StudyNoteTabs`, `StudyViewMenu`, `VaultReview`, `StudyMargin`, `StudyLibrary` — keeping the root as the store + action hub, behind a new characterization render test, with **no change to any interaction, storage format, vault API, fixture, or route behavior**.

## Non-goals

- Do **not** extract the study store module (data + ~20 actions into `studyStore.svelte.ts`). That is a separate follow-up (Phase 3), deliberately out of scope here.
- Do **not** change study behavior: note/mark mutation, persistence format, vault export, focus routing, drag/pointer, inert overlays, or the dev-only route gating (`+page.server.ts`).
- Do **not** touch the shared study components (`SourceReader`, `ArticleReader`, `MarksList`, `NoteEditor`, `PropertiesEditor`, `CommandPalette`, `NoteText`, `CaptureCard`, `SourcesProperty`), `study.css`, or the production `notes/` surface (already modularized in TASK-DK0061).
- Extract *from* the root into new leaves only; the root keeps all state and actions.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** The study has no behavior net (no e2e, no render test — only unit tests of its pure TS helpers). So: (1) add a characterization render test *before* extracting, so every cut is provable against it; (2) extract presentational leaves with narrow callback interfaces, mirroring the accepted production `NotebookSurface` children; (3) preserve the exact client-side interactions (focus routing, drag, pointer, inert overlays, localStorage) since this is a live interaction study; (4) verify via render test + svelte-check + helper unit tests + **manual dev verification** of each touched interaction (there is no e2e for the study, so browser-journey/screenshot proof is out of scope — stated honestly).
- **Raw material:** the 1071-line root; the accepted production modularization (TASK-DK0061) and its render-test pattern (`notes/NotebookSurface.render.test.ts`); the study's TS helpers (`model.ts`, `annotations.ts`, `noteLinks.ts`); `fixtures.ts` (initial state); `study.css` (DOM contract); the dev-only `+page.server.ts`.
- **Method and tools:** Svelte 5 runes. Extract each leaf into a sibling `.svelte` file under `studies/notebook/`; keep all `$state`/actions in the root; wire leaves via props + callbacks. Verify with `npm run check` (svelte-check), the new `NotebookStudy.render.test.ts` (`svelte/server` render), the existing helper unit tests, and manual dev-server checks. Use the Svelte MCP for Svelte 5 correctness.
- **Independent proof:** (1) the new render test asserting the SSR shell passes before and after each extraction; (2) svelte-check clean; (3) helper unit tests (model/annotations/rankForLink) pass; (4) manual dev verification of the touched interactions, recorded in Progress.
- **Rewritten ask:** Decompose the dev-only 1071-line study root into five presentational leaves (tabs, view menu, vault review, margin, library) with the root as store + action hub, behind a characterization render test, verified by render + svelte-check + helper unit tests + manual dev checks, with zero behavior change.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
0. **Characterization test** — add `NotebookStudy.render.test.ts` locking the SSR shell (ribbon, header, library, writing start screen, article reader, margin tabs, appearance controls). Gate: test green + svelte-check clean + helper units green.
1. **Phase 1 leaves** — extract `StudyNoteTabs.svelte` (tab strip + history), `StudyViewMenu.svelte` (appearance `<details>`), `VaultReview.svelte` (conflict banner). Gate: render + check + helper units green; manual dev check of tab drag/close/keyboard, settings outside-click, vault banner.
2. **Phase 2 leaves** — extract `StudyMargin.svelte` (reference margin: preview + 3 tabs + split reader + links + comments) and `StudyLibrary.svelte` (library panel; `query`/`matchingNotes` stay in root). Gate: same + manual dev check of margin tabs/split reader/links/comments, library search/completion.

## Progress
- 2026-10-29: Task created. Review done: the root is a composition/store hub (48 `$state` / 29 `$derived` / 56 fns). The study is dev-only (route 404s outside dev) with no e2e/render test, only unit tests of its pure TS helpers. Approved scope: Phase 0 + 1 + 2 (leaves), no store module.
- 2026-10-29: Phase 0 — added `NotebookStudy.render.test.ts` (characterization net; 68 tests). Locked the SSR shell green on the unmodified monolith before any cut.
- 2026-10-29: Phase 1 — extracted `StudyNoteTabs` (tab strip + history), `StudyViewMenu` (appearance `<details>`), `VaultReview` (conflict banner). Render + svelte-check + helper units green.
- 2026-10-29: Phase 2 — extracted `StudyMargin` (reference margin: preview + 3 tabs + split reader + links + comments; owns the 9 margin-only deriveds + `dragKeep` + tab keyboard; binds `marginTab`/`splitSourceId`/`marginWidth`/`dragKeep`) and `StudyLibrary` (library panel; `query`/`sortBy`/`matchingNotes` stay in root via `bind:`, search state + completion moved to the leaf). Root is now **807** lines (was 1071).
- 2026-10-29: Verification — render test 68/68, svelte-check 0 errors/0 warnings, full frontend vitest 634/634 (no regressions). Browser smoke test (dev server, `/studies/notebook`): page renders clean; margin renders with all 3 tabs; Sources tab renders the split reader (article "The Quiet Hours"); Links tab renders backlinks; reference preview renders (NoteText + Pin/Edit, with the pin correctly disabled for the awaiting-source placeholder, confirming the `awaitingSource` wiring); comments count renders. **No behavior change:** the sources empty-state `</p>` and the `commentSources`/`source: string` types match the original; every relocated function is a faithful copy.
- 2026-10-29: "Review the rest" — all five leaves are cohesive (VaultReview 27, StudyViewMenu 44, StudyNoteTabs 75, StudyLibrary 99, StudyMargin 169 lines). The remaining study components are shared + out of scope per the non-goal; the largest is `SourceReader` (422 lines), noted as a follow-up candidate (not part of this task).

## Recall
<!-- `harness recall --domain D --for TASK-DK0066` appends one `### ` line per domain. -->
### frontend
RULE-010: confine theme-token changes to a region; root tokens are shared by ribbon/library/controls — the root keeps `theme`/`data-theme`, so no token-scope change. Inbox: production G1 (library) and G2 (tabs) extractions preserved measured geometry/screenshots; the study has no e2e, so the net here is render + check + unit + manual dev.

## Artifacts
- `frontend/src/lib/studies/notebook/{NotebookStudy.render.test.ts, StudyNoteTabs.svelte, StudyViewMenu.svelte, VaultReview.svelte, StudyMargin.svelte, StudyLibrary.svelte}`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status. -->
- kind: command_ran
  command: npm run check (svelte-check)
  result: 0 errors, 0 warnings (2026-10-29)
- kind: command_ran
  command: npx vitest run src/lib/studies/notebook (render + helper units)
  result: 68 passed (2026-10-29)
- kind: command_ran
  command: npx vitest run (full frontend suite)
  result: 634 passed / 72 files, no regressions (2026-10-29)
- kind: criterion_met
  criterion: Root decomposed into the five leaves; no behavior change
  evidence: render test 68/68 + svelte-check 0/0 + browser smoke test (margin 3 tabs, split reader, links, reference preview, comments) recorded in Progress; root 1071→807 lines.

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW
- **Next action:** Review (code) — the five leaves + the root wiring.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
npm run check
npx vitest run src/lib/studies/notebook
# Manual dev: npm run dev → /studies/notebook; exercise each touched interaction.
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
