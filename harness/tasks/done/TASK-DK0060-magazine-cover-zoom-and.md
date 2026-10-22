---
id: TASK-DK0060
title: "Magazine cover zoom and hinged close"
owner: "Dhruv Khatod"
branch: "feat/magazine-cover-close"
base: "a5f37285e1d5f422bf69c3134abfb17063f03b28"
status: DONE
subproject: "layout"
depends_on: []
created: "2026-10-22"
updated: "2026-10-22"
---

## Goal

Magazine cover thumbnails open through the zoom controls and pointer-centered pinch, like other galleries. Boundary turns close the magazine with a hinged snapshot animation and land on the centered cover gallery.

## Non-goals

No new dependencies, backend changes, or redesign of ordinary magazine leaf turns or other gallery modes.

## Definition
- **Beyond the ask:** Preserve interruption, scene ownership, keyboard access, narrow viewports and reduced motion. Animate frozen surfaces, not live miniature page trees. Do not claim Firefox smoothness from Chromium evidence.
- **Raw material:** `commands/navigate.ts` cover/zoom paths, `commands/magazineScene.ts` native scene ownership, `flip.ts` boundary semantics, `CoverPage.svelte` real thumbnail DOM, `state.svelte.ts` camera/hit testing, `magazine-motion.e2e.ts` transition probes, RULE-009.
- **Method and tools:** Read the real input-to-command flow; test-first with Vitest and Playwright; reuse native View Transitions and existing cameras. Svelte autofixer, svelte-check, active LSP checks, verify-fast/full.
- **Independent proof:** Regressions observe an actual hinged frozen surface mid-animation, assert centered gallery endpoints for both boundaries at desktop/mobile, exercise pointed zoom, burst/interrupted input, reduced motion and missing API. Chromium and WebKit tests; manual Firefox check if its runtime is unavailable.
- **Rewritten ask:** Enable magazine cover zoom-to-page through existing input controls and add a polished, direction-aware hinged close at either reading boundary, settling on the centered gallery without moving the toolbar or trapping input.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 120

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Progress
- 2026-10-22: User requests a proper closing flip and centered cover; delegates creative decisions. Proposed restrained hinged cover/shadow, existing zoom controls, stationary toolbar and interruptible motion. Current magazine path uses stage-wide scale/dissolve and cover zoom bypasses the shelf gate.
- 2026-10-22: Implemented test-first; four initial hinge failures and one real pinch failure now pass. Visual review fixed native snapshot sibling stacking. Added Gecko per-page snapshot opening without live scaling, plus real DOM policy coverage. Full Chromium and focused WebKit suites pass; independent read-only review has no findings.
- 2026-10-22: User requests PR. PR #57 merged while this task ran; isolate this new PR onto current origin/main, preserving the unrelated local task-housekeeping commit on feat/reader-shell. Task base updated to the merged main snapshot for accurate seam scope.

## Recall
### 2026-10-22T06:19:10+00:00 frontend: RULE-009, INBOX, INBOX, INBOX, INBOX
### 2026-10-22T06:19:10+00:00 testing: RULE-007, RULE-005, INBOX, INBOX, INBOX

## Artifacts
- `frontend/src/lib/reader/commands/navigate.ts`, `input.ts`: shared gallery gates, pointed thumbnail opening, direction forwarding.
- `commands/magazineScene.ts`, `Reader.svelte`: owned, interruptible two-face snapshot hinge, correct stacking, fixed toolbar.
- `CoverPage.svelte`, `MagazineBook.svelte`: matching per-page snapshot names during Gecko cover zoom only.
- `commands/coverZoom.test.ts`, `commands/galleryScene.test.ts`, `frontend/tests/magazine-motion.e2e.ts`: command, ownership and real native DOM/input regressions.
- Local evidence: `harness-local/scratch/DK0060-{motion-red,pinch-red,motion-green,vitest,playwright-chromium,playwright-webkit,verify-full}.log`, paused closing/cover PNGs.
- Captures: ab4c3e45-f5c7-473e-8908-d2aaada87d46 (input gate), 59d74f44-88a0-4dc6-b3f6-8493a6fffceb (snapshot stacking), 336e105b-1f32-4c8c-a3cc-76eaef7c4931 (occupied preview port).

## Claims
- kind: gate_passed
  command: uv run harness/bin/harness.py task update TASK-DK0060 --status READY_FOR_REVIEW
  result: Automatic make verify-fast gate passed after rebasing the isolated PR onto origin/main.
- kind: command_ran
  command: cd frontend && npx vitest run
  result: 43 files, 458 passed.
- kind: command_ran
  command: cd frontend && npx playwright test --config harness-local/magazine.playwright.config.ts --workers=4
  result: Complete Chromium suite, 72 passed on isolated port 4176.
- kind: command_ran
  command: cd frontend && BROWSER=webkit npx playwright test --config harness-local/magazine.playwright.config.ts tests/magazine-motion.e2e.ts tests/gallery-scene.e2e.ts tests/pinch-motion.e2e.ts --workers=3
  result: 25 passed in WebKit.
- kind: command_ran
  command: make verify-full
  result: Fast gates passed; full backend/harness 932 passed, six skipped; unit 458 passed; stopped at browser startup because user-owned port 4173 is occupied. Browser suites ran separately above. Not a full-command pass.
- kind: criterion_met
  criterion: Boundary close hinges frozen pages and centers the cover; cover pinch selects its thumbnail without consuming it as ordinary camera magnification.
  evidence: Four hinge cases plus actual ctrl-wheel burst at B1 pass; paused screenshots checked and snapshot stacking guarded. Chromium/WebKit motion evidence only; forced-Gecko policy test is not Firefox rendering evidence.
- kind: criterion_met
  criterion: No new dependency or backend change; inputs remain interruptible with accessible still/fallback paths.
  evidence: Interrupted-before-commit, reduced-motion and missing-API browser regressions pass. Read-only final review returned no findings. Three changed Svelte components have no autofixer issues; svelte-check passed 0 errors/0 warnings.

## Blockers
- Literal full-command startup requires port 4173 to be free. Equivalent full Chromium suite passed on isolated port 4176; no user-owned process stopped.
- Manual Firefox check remains required: Playwright Firefox launch is unavailable in this environment. No Firefox frame-pacing claim.

## Terminal Status
- **Current state:** DONE at user-requested PR creation; automatic fast gate passed and verification limitations are recorded above.
- **Next action:** Review PR #59 and manually check Firefox. No merge requested.
- **PR:** https://github.com/dkhatod/thedailytea/pull/59
- **Merge commit:** None.

## Verification

```bash
make verify-fast
make verify-full
```
