---
id: TASK-DK0080
title: "Live wikilinks open notes, and source cards lose the false affordance"
owner: "Dhruv Khatod"
branch: ""
base: "2e0ee9f988b4e910add60e86173cc89b42341a34"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-31"
updated: "2026-10-31"
---

## Goal

In the notebook, a `[[link]]` in the live editor opens the note it names when the reader clicks its label, and shows its raw source (both brackets in the link colour) while the caret is inside it. The margin source cards stop showing a chevron that promises a dropdown, and the source reader's "Back to sources" row becomes a back arrow on the title's row.

## Non-goals

- The study surface (`NotebookStudy`, `StudyMargin`) keeps its current link behaviour; it passes no click handler.
- No change to link syntax, storage, resolution rules, or the read-mode `NoteText` renderer.
- No new setting: the behaviour is the one Obsidian readers already expect.

## Definition
- **Beyond the ask:** Keep every existing keyboard and touch affordance: a click that does not land on a label still places the caret, the source reader gains no extra row, and the back control keeps a 44 px target on coarse pointers.
- **Raw material:** `frontend/src/lib/studies/notebook/NoteEditor.svelte` (custom `wikilinkField`), `noteLinks.ts` (`collapsibleLinks`), `study.css` (`.cm-wikilink`), `SourceReader.svelte` `.split-head`, `NotebookMargin.svelte` `.source-card`, and the existing notebook e2e (`tests/notebook.e2e.ts`).
- **Method and tools:** Split the token geometry into `noteLinkTokens` + `isEditing`, mark the whole token in the editor, hit-test clicks against the visible label, pass a `(link) => boolean` handler from `NotebookSurface`, and move the back control into `SourceReader`'s header via `backLabel`.
- **Independent proof:** `npx playwright test tests/notebook.e2e.ts` (new case plus the source/back cases), `make verify-fast`, and rendered screenshots of the three states.
- **Rewritten ask:** Make live-editor wikilinks behave like Obsidian (click opens the note unless the caret is in the token; the whole `[[…]]` reads as one link), and remove the misleading chevron while replacing the source reader's back row with an inline back arrow.

## Plan
1. `noteLinkTokens` / `isEditing` in `noteLinks.ts`; `collapsibleLinks` keeps its contract on top of them.
2. `NoteEditor`: one decoration pass that colours the whole token and collapses only untouched links in live preview; hit-test the label and follow the link when the host resolves it.
3. `NotebookSurface.followLink` resolves the token and opens the note in the writing surface.
4. `SourceReader` gains `backLabel` and an inline back arrow; `NotebookSource` drops its own row and keeps one only while loading or failed.
5. `NotebookMargin` drops the chevron and its styles.
6. Cover the behaviour with unit tests (`noteLinks.test.ts`) and a notebook e2e case.

## Progress
- 2026-10-31: Implemented. `make verify-fast` passes; the new e2e case passes on Chromium. Two pre-existing notebook e2e failures (`title Enter and blur…`, `selected and copied links…`) and one study-polish case (`comment response is at least as prominent…`) fail on the base revision too.

## Recall
### 2026-10-31T04:20:54+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/studies/notebook/noteLinks.ts`, `NoteEditor.svelte`, `study.css`
- `frontend/src/lib/notes/NotebookSurface.svelte`, `NotebookSource.svelte`, `NotebookMargin.svelte`
- `frontend/src/lib/studies/notebook/SourceReader.svelte`
- `frontend/tests/notebook.e2e.ts` (new case: a [[link]] in the live editor opens its note, unless the caret is inside it)

## Claims
- kind: gate_passed
  gate: make verify-fast
  result: pass (ruff, pyrefly, import-linter, 747 backend+harness tests, svelte-check 0 errors)
- kind: command_ran
  command: npx playwright test tests/notebook.e2e.ts --grep "live editor opens its note"
  result: 1 passed
- kind: command_ran
  command: npx playwright test tests/notebook.e2e.ts --grep "saved reading discovery|a kept passage opens|source inspection works|a reference preview|shortcut narrow create from source"
  result: 18 passed
- kind: command_ran
  command: npx vitest run
  result: 865 passed (93 files)
- kind: command_ran
  command: npm run test:e2e (whole suite, Chromium, local)
  result: 353 passed, 1 failed — `compact-brief.e2e.ts` front-page rail slack −23 px, a font-metric geometry test that fails on the base revision in this environment (Chromium/macOS line boxes; see `playwright.config.ts`)
- kind: command_ran
  command: npx playwright test -c playwright.study.config.ts tests/studies/notebook-polish.study.ts
  result: 34 passed, 2 failed — `comment response is at least as prominent as its quoted context` (chromium + webkit), which also fails on the base revision (comment-card type scale, untouched here)
- kind: criterion_met
  criterion: a click on a collapsed link opens its note; a click inside the raw token places the caret
  evidence: notebook e2e case asserts both halves
- kind: criterion_met
  criterion: the whole `[[…]]` reads as one link while editing
  evidence: rendered span dump shows `.cm-wikilink` over `[`, `[Another note]` and `]`; screenshot of the source state
- kind: criterion_met
  criterion: no chevron on attached-article cards; the back control sits on the source title's row
  evidence: screenshots `/tmp/polish-sources.png`, `/tmp/polish-reader-close.png`; back box x=1073 inside `.split-head`

## Blockers
- none

## Terminal Status
- **Current state:** implemented and verified locally; not committed. Gate level: `verify-fast` (README: `--full` also runs the whole Playwright suite; that suite has one pre-existing `compact-brief` geometry failure in this environment, recorded above).
- **Next action:** owner review of the three states, then commit.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:** none yet

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
