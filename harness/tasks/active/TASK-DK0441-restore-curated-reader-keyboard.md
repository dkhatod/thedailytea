---
id: TASK-DK0441
title: "Restore curated reader keyboard article access"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-20"
updated: "2026-11-20"
---

## Goal
Make curated article controls discoverable and keyboard operable, and restore focus after closing.
## Non-goals
Do not change backend, crown, or unrelated user resources.
## Definition
- **Assumptions and readings:** DK0438 reports inaccessible headlines. Preserve the existing pointer and reader semantics and noninteractive output.
- **Questions asked:** None; the request specifies the outcome. Native buttons are preferable to custom roles; use the existing input path if needed.
- **Beyond the ask:** A keyboard reader can find, open, and return to the same article without disrupting page navigation.
- **Raw material:** DK0438 browser evidence, handoff, source, callers, and render tests.
- **Method and tools:** Trace input and rendering, add failing behavior tests, implement minimally, and check browser if feasible.
- **Independent proof:** Browser keyboard actions and consumer-level tests distinguish operable controls from decorative markup.
- **Rewritten ask:** Repair curated article keyboard access and focus without changing noninteractive output or layout.
## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** Keyboard readers discover and operate article controls and return to their place.
- **Plausible failure:** A focusable headline fails Space, steals page navigation, or becomes interactive in print and review.
- **Falsifier:** Exercise actual rendered controls and reader input; test noninteractive callers. Failure classes: silent omission, broken association, order and continuity.
## Plan
1. Trace callers and existing pointer, keyboard, and modal focus behavior.
2. Add failing behavior tests, then make the smallest cohesive repair.
3. Verify controls and focus, document evidence and limits, and gate the task.
## Progress
- 2026-11-20: Started against a shared dirty worktree; preserve all pre-existing changes.
- 2026-11-20: Added failing render, native key, and remount-focus tests before repair. Scoped native buttons to active curated reader sheets; delegate activation and restore by sheet and item. Review and print remain plain pages.
- 2026-11-20: The independent reviewer reported unsafe swap pressure. Did not start browser or services. Browser and full verification remain pending.
- 2026-11-20: Continued on the owner’s request. Test early-stop and broken association: native controls must pass page navigation and Escape, and a pointer activation must restore the clicked story rather than an unrelated focused story. Keep pointer and gallery handling unchanged. Pass the activation origin instead of trusting ambient focus; fall back to the reader host if the matching control is absent.
- 2026-11-20: Fresh review found a placed-headline regression. Test boundary off-by-one and broken association with the actual placed `data-page`/`data-item` shape and a non-active curated sheet without a control. Preserve only focus within the activated placed cell; otherwise fall back to the stage. No browser, server, or backend work.

- 2026-11-20: Attempted an isolated browser retest. Stopped before build or service launch after system memory free fell from 39% to 34% and swap use rose while copying the source and the stopped DK0438 database. No browser was opened. See Claims for the source manifest and limits.
- 2026-11-20: Ran a fresh isolated Chromium keyboard check on a fingerprinted source snapshot and a copy of the stopped DK0438 fixture database. The first probe incorrectly required a headline control after navigating to the next page; the follow-up measured controls on the initial active and inactive sheets. Full gates remain pending.
## Recall
### 2026-11-20T03:05:36+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/reader/curated-controls.render.test.ts`
- `frontend/src/lib/reader/curated-controls.input.test.ts`
- Earlier browser repro: `harness/tasks/active/TASK-DK0438-independently-verify-persisted-responsive.md`.
- Aborted retest snapshot: `/tmp/tdt-dk0441-i2ho5nE9/`; source manifest copy: `harness-local/agent-workflow/evidence/dk0441/manifest.sha256`, SHA-256 `104338911856b7e93fcd3f507602060ad1d894d37c2dcaae55f63d892593767d` (1,309 files). The snapshot includes tracked and non-ignored untracked backend/frontend files and `alembic.ini`; installed `node_modules` is linked, not hashed. HEAD was `e9bf68e990be6b0124e539322d0868b6530e3add`. It is not a final-revision manifest: after copying, `frontend/src/lib/reader/curated-controls.input.test.ts` and `frontend/src/lib/reader/state.svelte.ts` differed from the live tree. Concurrent edits may have occurred during capture.

- Fresh private browser evidence: `/tmp/tdt-dk0441-browser-97SDEsjc/` (source snapshot, `manifest.sha256`, `capture.txt`, build and runtime monitoring logs, browser scripts and logs). Manifest SHA-256 `8460af7a1f4bc183c62081d6357fefc5c306f4619f08323c816ac6052825d396`; HEAD `e9bf68e990be6b0124e539322d0868b6530e3add`. The 1,309 tracked and non-ignored untracked backend/frontend source files and `alembic.ini` matched both the live tree before and after copying and the snapshot; this cannot detect a transient edit that is reverted between scans. Frontend dependencies were linked from the shared installation and were not included in the source manifest.

## Claims
| claim | probe | result | not proved |
|---|---|---|---|
| The tests detect missing controls, intercepted native keys and detached focus. | Initial `cd frontend && npx vitest run src/lib/reader/curated-controls.render.test.ts` and `npx vitest run src/lib/reader/curated-controls.input.test.ts` | Render control failed before changes; both key tests failed before changes; remount focus failed before focus change. | Unit and SSR tests do not execute browser native keyboard behavior. |
| Scoped controls and nearby reader behavior pass targeted checks. | `cd frontend && npx vitest run src/lib/reader/curated-controls.render.test.ts src/lib/reader/curated-controls.input.test.ts src/lib/reader/reader.render.test.ts src/lib/reader/state.test.ts src/lib/reader/PrintEdition.render.test.ts src/lib/curated/page-plan.test.ts` | 6 files and 55 tests passed. | No browser, screen reader, physical print, layout or final integration proof. Shared worktree includes other edits. |
| The review regressions are detected and the focused tests pass. | Before repair: `cd frontend && npx vitest run src/lib/reader/curated-controls.input.test.ts --maxWorkers=1` on the shared working tree; after repair: `cd frontend && npx vitest run src/lib/reader/curated-controls.input.test.ts src/lib/reader/curated-controls.render.test.ts --maxWorkers=1` | Before: 4 failed, 4 passed. After: 11 passed across 2 files. A test double for `closest` was corrected after the first repair run; that intermediate run had 1 failure. | No real browser or native button behavior; the initial red used the earlier version of that test double. |
| Final frontend type and Svelte checks pass. | `cd frontend && npm run check` | 0 errors and 0 warnings after the repair. | Full verification and browser tests not run. |
| Placed pointer activation restores only the focused headline in the exact clicked cell; an inactive curated sheet with no control falls back to the stage. | Red first on the shared working tree: `cd frontend && npx vitest run src/lib/reader/curated-controls.input.test.ts --maxWorkers=1`; final: `cd frontend && npx vitest run src/lib/reader/curated-controls.input.test.ts src/lib/reader/curated-controls.render.test.ts --maxWorkers=1`. | Red: 1 failed, 9 passed; the placed headline focus assertion failed before the fix. Final: 14 passed in 2 files. After red, expanded the placed test to include a same-key different cell and made the curated fixture model the nested page and assert inactivity. | DOM-shaped test doubles, not a browser; red ran on the current shared worktree, not a clean base revision. |
| Final frontend type and Svelte checks pass after the fresh fix. | `cd frontend && npm run check` | 0 errors and 0 warnings. | No full gate or browser; Svelte MCP autofixer is not installed locally and was not downloaded. |

| Browser retest was stopped for worsening headroom, not merely high swap allocation. | `memory_pressure`, `sysctl vm.swapusage` before and after isolated source and stopped database copy; 3 samples at five-second intervals | Free percentage fell from 39% to 34%; swap use rose from 8518.06 to 8574.19 MiB. Three subsequent samples showed 34–35% free and unchanged 580496 swapouts; a later check showed 34% free and 8801.75 MiB swap used. Initial disk free was 96 GiB. No build, services, or browser were launched. | This is a point-in-time safety decision, not proof that swap allocation alone is unsafe or that the machine cannot run the stack later. Tab, Enter, Space, navigation, focus restoration, active/inactive sheets, print and review remain untested on the final revision. |
| A sampled persisted phone reader supports native headline keyboard activation and focus return. | Isolated headless Chromium: `browser3.log`; real Tab, Enter, Space, Escape and ArrowRight key events on the fingerprinted source snapshot and copied fixture DB. | Tab reached a headline. Enter and Space each opened a dialog; Escape closed it and returned focus to the same article control. ArrowRight changed the current page. On the initial view, five sheets had 7, 0, 0, 0 and 0 headline controls. The four print sheets had no headline controls. | One fixture, viewport and browser only. DOM focus was checked, not visual focus; print DOM was checked, not a physical print or PDF rendering. Review was not checked. After ArrowRight, the sampled view had no headline buttons; no claim is made about whether that page should contain one. |
| The browser check ran without triggering the memory stop threshold. | Build and service/browser monitor logs in the private evidence directory; stop at an 8-point drop in free memory or a 128 MiB swap-use increase. | Build free-memory minimum was 56%; the successful browser run started at 58%, had a 58% minimum and ended at 58%; swap use remained 7838.75 MiB. Owned browser, services and copied Postgres were stopped. | Point-in-time sampling does not prove all transient pressure was observed. The linked dependency installation was not fingerprinted. |
| Initial attempts and scope corrections are visible. | `api.log`, `browser2.log`, `browser3.log` in the private evidence directory. | The first API start used the wrong ASGI entry point and exited before browser launch. The first browser run passed keyboard and print-DOM checks but failed a test requiring a control after navigation; the next run tested active and inactive sheets before navigation and passed. | The first failed assertion does not establish a product defect or prove the navigated page should have a control. |
## Blockers
- Full final-revision verification and review-surface checks remain pending. Visible focus and rendered or physical print were not independently checked.

## Terminal Status
- **Current state:** Implementation, focused tests, and a sampled isolated browser keyboard check are present; full verification and review-surface checks remain open.
- **Next action:** Check review and rendered print if feasible, confirm the final source and dependencies, then run `harness task update TASK-DK0441 --status READY_FOR_REVIEW --full`. The Svelte autofixer CLI was not locally installed and was not downloaded.
- **PR:** none.
- **Merge commit:** none.

## Verification

Focused frontend Vitest (14 tests, 2 files) and `npm run check` passed after the fresh fix. Full gate and browser remain pending.
