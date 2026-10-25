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
- max_tool_calls: 100

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Establish study isolation, fixtures and interaction expectations.
2. Explore the agreed workflow in the real Svelte frontend.
3. Verify browser journeys, record limitations and create a checkpoint for user review.

## Progress
- 2026-10-25: User explicitly selected a Svelte UI study with checkpoint commits. Created a dedicated branch from detached HEAD; existing untracked HTML studies excluded.
- Integration investigation: real ArticleReader owns modal focus and history. Added optional host header actions/back label with unchanged production defaults; reference text uses a separate study view. Tool-call allowance extended before exhaustion to cover SvelteKit 3/LSP compatibility investigation and desktop/narrow cross-engine verification.

## Recall
### 2026-10-25T00:23:56+00:00 frontend: RULE-009, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Study: http://127.0.0.1:5191/studies/notebook (development only).
- frontend/src/lib/studies/notebook/README.md — journey, commands and deliberate limits.
- frontend/src/lib/studies/notebook/{NotebookStudy,NoteText}.svelte, model.ts, fixtures.ts, study.css.
- frontend/src/routes/studies/notebook/ — isolated route and production guard tests.
- frontend/playwright.study.config.ts and frontend/tests/studies/notebook.study.ts.
- harness-local/scratch/notebook-{desktop,narrow}-final.png (personal screenshots; not committed).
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
  result: pass — 18 tests, 9 scenarios each in Chromium and WebKit
- kind: command_ran
  command: cd frontend && npm run build
  result: pass
- kind: criterion_met
  criterion: Study returns 404 outside development
  evidence: Loader unit tests and HTTP 404 from built preview on port 5192; development returns 200.
- kind: criterion_met
  criterion: Reference navigation preserves draft and caret; reopening reading restores source scroll
  evidence: Browser scenarios pass in Chromium and WebKit, including a 300px reading-position regression.
- kind: command_ran
  command: make verify-fast
  result: fail — both attempts stop at Pyrefly imports in older ignored Python scratch probes; no READY_FOR_REVIEW transition.

## Blockers
- Repository-wide verify-fast: ten pre-existing harness-local/scratch Python probes import playwright.sync_api, absent from the project Python environment. Ruff passes; Pyrefly stops the gate. Logs: harness-local/scratch/notebook-verify-fast{,-retry}.log. No Python dependency/configuration workaround or verification bypass was added.
- Repository-wide scrub also flags fourteen existing email literals in unrelated tests/fixtures; no staged study file is reported. No public-push clearance is claimed.
- Firefox, real touch/IME and screen readers need manual checks. Production notes/editor/queries/export are outside study scope.

## Terminal Status
- **Current state:** BLOCKED for repository-wide gate; first Svelte UI checkpoint is available for visual iteration with targeted frontend verification.
- **Next action:** User tries the study and reports library/reference ergonomics. Resolve the unrelated local Python probe environment before formal READY_FOR_REVIEW; no full-suite or production-readiness claim.
- **PR:**
- **Merge commit:**

## Verification

```bash
cd frontend && npm run check
cd frontend && npm run test:unit -- --run
cd frontend && npx playwright test --config=playwright.study.config.ts
cd frontend && npm run build
make verify-fast # blocked as described above
```

The official Svelte autofixer reports no issues in changed components. Its optional Map/bind:this advice was not applied: the caret cache is intentionally command-only, and native textarea selection requires the element reference. Active LSP checks were requested; the installed server cannot discover SvelteKit 3 inline Vite configuration and falls back to older Svelte syntax. Verified false positives use full reported rule identities (svelte:unknown, ts:-1, ts:2307); actual project compiler and browser evidence remain the authority. No production configuration was changed for the LSP.
