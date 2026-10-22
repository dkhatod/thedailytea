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

Magazine cover thumbnails open through one continuous zoom-to-page, including pointer-centered pinch and toolbar zoom. First-back closes the cover fully before centering it. Last-forward slides the finished magazine aside, revealing the front cover, then centers it. The desk and toolbar stay still.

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

## Rework Definition — motion preview and zoom latency
- **Professional standard beyond the request:** Separate perceived motion continuity from rendering latency. Measure the live reader before proposing a performance fix; show the finish gesture before replacing shipped behavior.
- **Raw material:** User rejected simultaneous hinge/center, requested a full close followed by centering, a slide-away completion gesture, and reported delayed, unanimated cover zoom. Existing native scene/input code, production preview, timing traces, and the repository’s reader mockup are the sources.
- **Methods/tools:** Standalone approved HTML motion study in `docs/mockups/reader/`; browser-rendered checks at desktop/mobile/reduced motion. Independently trace and measure real cover zoom with Playwright and scene/long-task timestamps. User approved all three movements for production implementation; add failing behavior regressions before modifying the reader.
- **Independent proof:** Browser rendering and animation probes validate the study; measured trace identifies whether the live reader stalls before or during the transition. User approval of the movement is required before keeping it in the reader.
- **Exact request:** Implement the approved close-then-center, finished slide-away-to-cover, and continuous thumbnail-to-page opening. Investigate the reported lag without masking it with decorative motion; verify native animation progression and landing in Chromium/WebKit, and retain explicit Firefox coverage limits.

## Rework Definition — boundary alignment
- **Beyond the ask:** Scrub real native scenes and repeated close/open cycles, including interruption; endpoint-only tests cannot prove physical continuity. Preserve the approved finished-magazine slide.
- **Raw material:** User reports disconnected first-back close and half-covered pages on both arrow reopen paths. Paused production Chromium captures reproduce a missing middle group position, retained filled WAAPI effects, and a spine that translates during the fold.
- **Methods/tools:** Strengthen Playwright assertions before each fix; verify valid intermediate geometry, owned-effect cleanup, and shared stationary spine during opening. Inspect paused frames in Chromium/WebKit desktop and phone. Reuse snapshots and existing motion; no dependencies.
- **Independent proof:** Native computed keyframes must contain valid dimensions at every beat, group/face matrices must share a hinge, and completed/cancelled effects must not survive to the next scene. Full unit/browser suites and repository gates, with explicit Firefox limits.
- **Exact request:** Repair the existing first-page close and gallery-to-first/last opening so paper stays connected and no stale effect or moving hinge covers half the destination. Keep last-page-to-gallery choreography unchanged.

## Artifacts
- `frontend/src/lib/reader/commands/navigate.ts`, `input.ts`: shared gallery gates, pointed thumbnail opening, direction forwarding.
- `commands/magazineScene.ts`, `Reader.svelte`, `motion.ts`: owned two-beat close/center, frozen finished-book slide, explicit snapshot layers and short miniature handoff.
- `CoverPage.svelte`, `MagazineBook.svelte`: matching per-page snapshot names during cover zoom in every native-capable engine.
- `commands/coverZoom.test.ts`, `commands/galleryScene.test.ts`, `frontend/tests/{magazine-choreography,magazine-motion,reader}.e2e.ts`: immediate openings, close-before-center, finish slide, snapshot layers and consumed/fresh wheel runs.
- `docs/mockups/reader/study-magazine-motion.html`: standalone user-approved movement study; no external assets/dependencies.
- Rework evidence: `harness-local/scratch/DK0060-{opening-before,opening-after}.jsonl`, `DK0060-production-*.png`, rework unit/Chromium/WebKit/full-gate logs and choreography/stacking/ghost/tail red logs.
- Local evidence: `harness-local/scratch/DK0060-{motion-red,pinch-red,motion-green,vitest,playwright-chromium,playwright-webkit,verify-full}.log`, paused closing/cover PNGs.
- Captures: ab4c3e45-f5c7-473e-8908-d2aaada87d46 (input gate), 59d74f44-88a0-4dc6-b3f6-8493a6fffceb (snapshot stacking), 336e105b-1f32-4c8c-a3cc-76eaef7c4931 (occupied preview port).

## Claims — earlier approved revision
- kind: gate_passed
  command: uv run harness/bin/harness.py task update TASK-DK0060 --status READY_FOR_REVIEW
  result: Automatic make verify-fast passed on the final rework; no skip-verify used.
- kind: command_ran
  command: cd frontend && npx vitest run
  result: Final rework — 43 files, 462 passed.
- kind: command_ran
  command: cd frontend && npx playwright test --config harness-local/magazine.playwright.config.ts --workers=4
  result: Final complete Chromium suite, 82 passed on isolated port 4176.
- kind: command_ran
  command: cd frontend && BROWSER=webkit npx playwright test --config harness-local/magazine.playwright.config.ts tests/magazine-choreography.e2e.ts tests/magazine-motion.e2e.ts tests/gallery-scene.e2e.ts tests/pinch-motion.e2e.ts --workers=3
  result: Final focused WebKit suite, 35 passed; includes phone thumbnail openings and both wheel-tail boundary scenes.
- kind: command_ran
  command: make verify-full
  result: Rework run passed fast gates, full backend/harness 932 passed (six skipped) and unit phase; stopped at browser startup because user-owned port 4173 is occupied. After the final wheel-tail fix, all 462 units and the complete/focused browser suites were repeated separately. Not a full-command pass.
- kind: criterion_met
  criterion: First-back fully closes before centering; last-forward slides the frozen magazine aside, revealing the cover before centering.
  evidence: Native group/face keyframes, sibling layers and centered endpoints checked at desktop/phone. Paused production Chromium frames inspected at multiple beats. Chromium/WebKit motion evidence only; no Firefox rendering claim.
- kind: criterion_met
  criterion: Cover click/pinch/toolbar zoom is one immediate native thumbnail-to-reading-spread flight without a veiled duplicate render.
  evidence: Three command regressions and native click/pinch desktop/phone probes; 600 ms geometry with a 120 ms miniature handoff. Page images must be above the desk. Final Chromium fixture probe observed movement at 43/40 ms and settling by 676/640 ms, no long tasks. A minute-long delay was not reproduced locally.
- kind: criterion_met
  criterion: Interruption remains available, but spent wheel tails do not cancel either boundary animation.
  evidence: Read-only review found ordinary wheel cancellation; two unit regressions failed before moving the spent-run guard ahead of scene cancellation. Unit/native-browser probes now preserve tails and allow fresh interruption after quiet. Reduced-motion, unsupported API, and interruption-before-commit checks pass.
- kind: command_ran
  command: cd frontend && npm run check && npm run build
  result: Final build passed; svelte-check 0 errors/0 warnings. Reader autofixer has no issues; existing lifecycle suggestions retained. Active LSP probe reported no errors (six confirmed clean; four unconfirmed), supplemented by svelte-check.

## Claims — boundary alignment rework
- kind: gate_passed
  command: uv run harness/bin/harness.py task update TASK-DK0060 --status READY_FOR_REVIEW
  result: Automatic make verify-fast passed on the final alignment fix; no skip-verify used. Log: harness-local/scratch/DK0060-alignment-gate.log.
- kind: command_ran
  command: cd frontend && npx playwright test --config harness-local/magazine.playwright.config.ts --workers=4
  result: 88 complete Chromium browser cases passed on the final implementation; six new cases plus stronger intermediate close assertions.
- kind: command_ran
  command: cd frontend && BROWSER=webkit npx playwright test --config harness-local/magazine.playwright.config.ts tests/magazine-choreography.e2e.ts tests/magazine-motion.e2e.ts tests/gallery-scene.e2e.ts tests/pinch-motion.e2e.ts --workers=3
  result: 41 focused WebKit behavioral cases passed. Not incoming-image visual evidence; see blockers.
- kind: command_ran
  command: make verify-full
  result: Initial 180-second command exceeded its deadline in browser tests. A 360-second retry passed fast phases, full backend/harness (932 passed, six skipped), units (462 passed), then failed at occupied port 4173. No full-command pass. Isolated browser suites above passed separately.
- kind: criterion_met
  criterion: First close and both arrow openings preserve one connected spine, without stale close effects controlling a new opening.
  evidence: Four initial geometry/lifecycle failures and four stationary-spine failures reproduced before fixes. All now pass. Paused Chromium desktop/phone frames inspected; first close keeps the under-page opaque until the cover is flat. Finished slide choreography is retained. Static review found no issues; not runtime evidence.
- kind: command_ran
  command: Active LSP probe of magazineScene.ts and magazine-choreography.e2e.ts; Reader Svelte autofixer
  result: Both TypeScript files actively checked with no LSP errors. Existing auxiliary style warnings/hints remain; compiler check is clean. Reader autofixer has no issues, existing lifecycle suggestions retained; no Svelte component edited.

## Blockers
- Literal full-command startup requires port 4173 to be free. Equivalent full Chromium suite passed on isolated port 4176; no user-owned process stopped.
- Manual Firefox check remains required: Playwright Firefox launch is unavailable in this environment. No Firefox frame-pacing claim.
- Manual Safari visual check also required: automated WebKit screenshots omit incoming View Transition images despite correct computed styles. A minimal standalone green OLD → red NEW named-box crossfade has the same missing-new-image result. Root stacking, named-stage and perspective probes did not resolve this; no speculative product workaround shipped.

## Terminal Status
- **Current state:** DONE — boundary alignment followup added to PR #59; automatic fast gate, complete Chromium and focused WebKit behavioral suites passed.
- **Next action:** Review PR #59 and manually check Safari/Firefox on target hardware. No merge requested.
- **PR:** https://github.com/dkhatod/thedailytea/pull/59
- **Merge commit:** None.

## Rework Progress
- 2026-10-22: Reopened task after user rejected the existing close transition. Built standalone motion study; Chromium/WebKit desktop/phone probes pass for close-before-center, finished slide, source-thumbnail opening, reduced motion, and no page errors. Corrected invalid SVG ampersand and text-transform-sensitive probe assertions during study verification.
- 2026-10-22: User: “I like them all implement.” All three study motions approved. Timing investigation subagent exceeded its 240-second deadline without returning findings; direct Chromium probes then measured the old two-stage ~1 s opening and the new one-flight path.
- 2026-10-22: Rework regressions first failed: six choreography cases, two Chrome/WebKit input commands, desk-over-sheet stacking, long miniature ghosting, and both ordinary wheel-tail scenes. Fixed the source paths rather than just their endpoints. Snapshot frame width assertions include captured ancestor scale; visual scrubbing uses one shared scene clock, not independent progress for animations of different duration.
- 2026-10-22: Final evidence: 462 units, 82 complete Chromium browser tests, 35 focused WebKit browser tests, production build/check and paused-frame review. Read-only review’s spent-wheel finding is fixed and guarded. Captures: fc0b7233-1ded-4df9-8630-601a0654f6dc (one-flight opening), a244128d-99e7-4048-9ba5-0d5c89dc1716 (snapshot visibility), e20330ae-f1ee-47e7-ab29-91895ae11c6f (ordinary wheel tail), 6ce2ff17-f591-419b-b7e0-243dc7bd23cf (investigation deadline).

## Boundary alignment progress
- 2026-10-22: User rejects first-page close and gallery-to-first/last arrow flips while retaining the last-page slide-away. Reopened existing task and PR branch.
- 2026-10-22: Paused real scenes exposed inherited DOMRect fields lost by object spread, seven filled animations surviving into the next scene, and a native group tween moving the spine during the fold. Added failing geometry/lifecycle and stationary-spine tests before implementation. Explicit rect geometry, owned Animation cancellation, and align-before-fold opening fix the three causes; softer perspective and opaque face handoff keep paper connected. No new dependency or backend/Svelte change.
- 2026-10-22: Final evidence: 462 units, 932 backend/harness (six skipped), 88 complete Chromium and 41 focused WebKit behavioral tests. Chromium paused frames inspected at desktop/phone; incoming WebKit images need manual Safari evidence because even a minimal native transition loses new-image screenshot pixels. Full-command retry remains blocked by port 4173. Broad read-only investigation timed out at 180 seconds; smaller static review completed with no findings.
- Artifacts: `commands/magazineScene.ts`, `tests/magazine-choreography.e2e.ts`; local `DK0060-alignment-*.log`, `DK0060-spine-red.log`, `DK0060-align-{before,after}.json`, engine/width-named paused PNGs, and minimal WebKit probe under `frontend/harness-local/`.
- Captures: e0a70956-1b92-442a-9d01-5e48e7d94f26 (DOMRect getters), cb57063e-ee00-4baa-a231-e21d5085ccf0 (effect ownership), 1907b60c-21b1-4bf1-9b80-80914e4c9ca6 (stationary spine), 2eb8e008-bded-43a3-be0a-eb59ba073513 (WebKit visual limit), ad11ecdf-ac6e-43e0-9413-a3ae89752ee5 (delegation deadline), b9ccce1c-1f11-451f-887f-11ef5c1293c0 (full-gate environment).

## Verification

```bash
make verify-fast
make verify-full
```
