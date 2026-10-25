---
id: TASK-DK0061
title: "Svelte reader notebook navigation study"
owner: "Dhruv Khatod"
branch: "study/reader-notebook"
base: "8d8832a03a218e6b33f93415e05600b939c72947"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: "reader"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-25"
updated: "2026-10-25"
---

## Goal

Provide a DEV-only, fixture-backed Svelte visual study for the approved source-note/library/reference workflow, preserving the real reader UI and normal application routes. Create a verified checkpoint commit for browser review; this is exploratory UI, not production notebook delivery.

## Non-goals

No backend/schema/API changes, production notebook persistence, external editor adoption, real user data, live query language, complete MOC/export settings, deployment or PR. Existing HTML studies remain untouched.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve draft/caret and reading context across reference navigation; keep fixture persistence honest, source-note creation intentional, global discovery accessible, and keyboard/narrow-screen behaviour usable. Isolate the study from production.
- **Raw material:** User-approved conversation: source note enters library on first saved writing; library is global; references do not replace draft; hover only on in-note links; existing ArticleReader.svelte and reader settings/marks types; docs/ARCHITECTURE.md principles and boundaries; harness/README.md gate contract.
- **Method and tools:** Svelte 5 and existing local fonts; real ArticleReader with injected fixture callbacks; isolated dev route and small study-specific components/state; Svelte autofixer, svelte-check, Vitest, Playwright Chromium/WebKit, screenshot inspection, Git checkpoints. No dependencies.
- **Independent proof:** Executable draft/reference navigation checks, dev-route isolation checks, frontend type/build checks and rendered desktop/narrow screenshots. Firefox needs manual verification; no unsupported engine claims.
- **Rewritten ask:** Build a reversible Svelte UI study using the actual reader and sample material so we can review the reading-to-writing/library/reference journey in the browser and iterate through small verified commits, without implementing a production notes system.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 125

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Establish study isolation, fixtures and interaction expectations.
2. Explore the agreed workflow in the real Svelte frontend.
3. Verify browser journeys, record limitations and create a checkpoint for user review.

### Approved second checkpoint: multi-source references
- Scope: editable Sources in this development-only study, two source fixtures with independent annotations, grouped source/material filtering, quote context for comment references, retained kept items after source removal, full reader access and return-context preservation. No general property editor, final editor adoption, autosave/new-note overhaul, divider resizing or sync implementation in this slice.
- Files: fixtures.ts for source catalog/captures; NotebookStudy.svelte for source association, reader host and compatible local persistence; small study components for editable source links and reusable capture cards; study.css for their scoped presentation; notebook.study.ts for browser proof; README for limits.
- Proof first: add failing browser journeys for adding/filtering sources, kept-item removal/reload and editing another source in the reader without losing draft/caret/scroll. Add a legacy-v1-storage case so existing study work is not silently reassigned or discarded.
- Verification: active changed-path diagnostics plus actual Svelte compiler/autofixer, all frontend unit tests, Chromium/WebKit journeys, production build and screenshots. Recheck repository gate; do not change unrelated Python dependencies or claim full-suite readiness if it remains blocked.
- User authorised implementation with “Ok let's do it”. Iteration allowance: 125 tool calls / 4h / at most 3 root-cause attempts. Extended from 100 before exhaustion because exact dispositions for stale Svelte LSP fixture exports consumed 25+ tool operations, and independent review found three additional source/focus regressions requiring failing checks and fixes. No scope or duration expansion. Preserve the discussion requirements above; this checkpoint intentionally implements only the approved multi-source journey.

## Progress
- 2026-10-25: User explicitly selected a Svelte UI study with checkpoint commits. Created a dedicated branch from detached HEAD; existing untracked HTML studies excluded.
- Integration investigation: real ArticleReader owns modal focus and history. Added optional host header actions/back label with unchanged production defaults; reference text uses a separate study view. Tool-call allowance extended before exhaustion to cover SvelteKit 3/LSP compatibility investigation and desktop/narrow cross-engine verification.

### Feedback after checkpoint ea47d27 — decisions and remaining requests
Multi-source references are now implemented as the second checkpoint described above. The remaining discussion items are not implied implementations; historical “no product code changed” statements below refer to those earlier discussion turns.
- **Latest clarification:** user meant reader indicators for highlights and short comments, not passage-to-long-form-note backlinks. The latter was an assistant overextension, not approved scope. User asks whether that additional relationship is useful; it remains optional discussion, not planned implementation. Recommended simpler model: highlight background plus an independent comment underline, with both visible when applicable; clicking the comment mark reveals the comment and its quote. Exact appearance is still a proposal.
- Initial feedback interpretation (passage-to-note part superseded above): user wants to preserve the writing UI, add passage-to-note indicators that coexist with highlights, clickable connected notes, editable typed/reusable properties including source links, autosave instead of Save note, collection bookmarking, editor-mode icons, source-scoped note discovery with All notes fallback, quoted context on comment references, references spanning every attached source, a resizable reference divider and full-reader access from a source. Current overlapping Notebook/back/Library/Write destinations are confusing. Requested Obsidian/Omnisearch research; no implementation in this discussion.
- Explicit decision: entering Notebook resumes the last note edited for that article. First-visit source-note draft is the assistant's proposed fallback, not separately approved. The side library scope remains independent of the main editing target.
- Explicit decision: choosing New note immediately creates an autosaved Untitled note in the library, even before writing. It stays findable after leaving/reloading and can be renamed inline. This deliberate creation action is separate from merely opening an article; automatic source-note creation still needs its own agreed threshold. Not implemented yet.
- Multi-source refinement discussed: adding a source makes its highlights/comments available without inserting document text or switching editors; browse all attached sources grouped by article, with source and material-type filters; comment references include their quote; open a source in the full reader and return with writing context preserved. Keep for reference pins material separately from quoting it. Initial source picker scoped to articles available in the app; external import not selected.
- Explicit decision: removing an article from Sources retains items explicitly kept for the note, including their quote/source link. Only its other source-derived browsing material disappears. Never delete original article annotations or alter quotations already in the document. Kept references are therefore distinct from the list derived from Sources. No product code changed.
- Proposals, not settled: comment-marker appearance (long-form note markers deferred); one Notebook entry; Library as a pane toggle; modifier-click on app note rows to edit; first real edit replacing first Save as the source-note library threshold; sources as a link-list property. Exact marker/click behaviour, property type-change scope and final editor integration need a full design agreement.
- Terminology: user confirms that calling reader comments Notes caused the confusion. Working vocabulary: Highlight = selected passage emphasis; Comment = short annotation attached to a passage; Note = long-form notebook document; Notebook = writing workspace; Library = note browser; References = source material consulted alongside writing. Reader annotation UI must not use Notes to mean comments.
- Additional explicit requests: compact edit/delete icons for comments rather than space-consuming text actions, and editable note titles. Accessibility labels, keyboard/touch access, rename validation and link preservation are design requirements, not reasons to add visible text buttons back everywhere. No product code changed yet.
- Future direction from user: an Obsidian extension for synchronisation with this application, not merely one-way export. Preserve this as a design constraint; no sync implementation, protocol, conflict policy, file layout or new backend schema is selected. Stable identity across title changes and property/link round-trip fidelity are recommendations to evaluate when designing that integration.
- Research: official Obsidian property/search Markdown and Omnisearch README, notes-indexer, query parser and search-engine source. Omnisearch's weighted fuzzy full-text search and Obsidian core's structured property search are distinct. No plugin copied or dependency selected.

## Recall
### 2026-10-25T00:23:56+00:00 frontend: RULE-009, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Study: http://127.0.0.1:5191/studies/notebook (development only).
- frontend/src/lib/studies/notebook/README.md — journey, commands and deliberate limits.
- frontend/src/lib/studies/notebook/{NotebookStudy,NoteText,SourcesProperty,CaptureCard}.svelte, model.ts, fixtures.ts, study.css.
- Second checkpoint: editable source list, grouped per-source captures, quote context for comments, kept captures independent of source membership, real per-source reader and compatible local storage payload v2.
- frontend/src/routes/studies/notebook/ — isolated route and production guard tests.
- frontend/playwright.study.config.ts and frontend/tests/studies/notebook.study.ts.
- harness-local/scratch/notebook-{desktop,narrow}-final.png (first checkpoint); multi-source-{chromium,webkit}-{desktop,kept,narrow}.png (second checkpoint). Personal screenshots, not committed.
- Read-only review run 72dacfb3-888b-4264-aabe-c488d85d396c: all three findings reproduced with failing browser checks, fixed and verified in Chromium/WebKit.
- No PR requested; the checkpoint commit carries this task and the study.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: cd frontend && npm run check
  result: pass — zero errors and warnings
- kind: command_ran
  command: cd frontend && npm run test:unit -- --run
  result: pass — 45 files, 468 tests
- kind: command_ran
  command: cd frontend && npx playwright test --config=playwright.study.config.ts
  result: pass — 36 tests, 18 scenarios each in Chromium and WebKit
- kind: command_ran
  command: cd frontend && npm run build
  result: pass
- kind: criterion_met
  criterion: Study returns 404 outside development
  evidence: Loader unit tests plus fresh HTTP 404 from the second-checkpoint built preview on port 5193; development route responds normally.
- kind: criterion_met
  criterion: Reference navigation preserves draft and caret; reopening reading restores source scroll
  evidence: Browser scenarios pass in Chromium and WebKit, including a 300px reading-position regression.
- kind: criterion_met
  criterion: Kept quote/comment references survive source removal and reload; source readers keep independent annotations and positions
  evidence: Second-checkpoint browser journeys include removal, legacy-v1 migration, annotating the other source, cleared deleted-passage selection, keyboard focus fallbacks and a fresh 390px viewport.
- kind: command_ran
  command: make verify-full; make verify-fast
  result: fail — full and fast retry both stop at the same ten Pyrefly imports in older ignored Python scratch probes; no READY_FOR_REVIEW transition.

## Blockers
- Repository-wide verify-fast: ten pre-existing harness-local/scratch Python probes import playwright.sync_api, absent from the project Python environment. Ruff passes; Pyrefly stops the gate. Latest logs: harness-local/scratch/multi-source-verify-{full,fast}.log. The full gate stops before later stages; no full-suite clearance is claimed. No Python dependency/configuration workaround or verification bypass was added.
- Repository-wide scrub also flags fourteen existing email literals in unrelated tests/fixtures; no staged study file is reported. No public-push clearance is claimed.
- Firefox, real touch/IME and screen readers need manual checks. Production notes/editor/queries/export are outside study scope.

## Terminal Status
- **Current state:** BLOCKED for repository-wide gate; the second, multi-source Svelte checkpoint is available for visual iteration with targeted frontend verification.
- **Next action:** User reloads the study, adds The long way home in Sources and tries filtering/keeping/removing it. Select the next focused slice after feedback; autosave/Untitled creation, inline title editing, comment labels/icons, generic typed properties and divider resizing are still pending. Resolve the unrelated Python probe environment before formal READY_FOR_REVIEW; no production-readiness claim.
- **PR:**
- **Merge commit:**

## Verification

```bash
cd frontend && npm run check
cd frontend && npm run test:unit -- --run
cd frontend && npx playwright test --config=playwright.study.config.ts
cd frontend && npm run build
make verify-full # blocked in the fast stage as described above
make verify-fast # retry confirms the same environment blocker
```

The official Svelte autofixer reports no issues in changed components. Its optional Map/bind:this advice was not applied: the caret cache is intentionally command-only, and native textarea selection requires the element reference. Active LSP checks were requested; the installed server cannot discover SvelteKit 3 inline Vite configuration and falls back to older Svelte syntax. Verified false positives use full reported rule identities (svelte:unknown, ts:-1, ts:2307); actual project compiler and browser evidence remain the authority. No production configuration was changed for the LSP. Second-checkpoint active probes also expose a stale fixtures module (missing exports/sourceId cascades, exact ts:2305/7006/2339 identities). Current declarations, the zero-error actual compiler, official Svelte 5.57.2 autofixer and compiled browser results contradict those 24 reports. They are dispositioned false positives; one probe path remains unconfirmed. This is not a claim of clean LSP coverage.
