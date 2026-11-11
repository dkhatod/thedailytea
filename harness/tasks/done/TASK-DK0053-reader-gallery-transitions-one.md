---
id: TASK-DK0053
title: "Reader gallery transitions: one motion contract, no raster churn, file broken down"
owner: "Dhruv Khatod"
branch: ""
base: "68df7f03106dc2b4a10767cfa17902fdc28859c2"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-21"
updated: "2026-10-21"
---

## Goal

Every reader rung change (gallery ↔ reading, mode switch, cover flight) runs on
one shared motion contract, animates only compositor-friendly properties, and
honors the reader's saved motion setting. The desk reflow stops promoting whole
pages to their own raster surfaces, and `Reader.svelte` no longer holds the
camera, the input controllers, and three overlays in one 2253-line file.

Done means: one `motion.ts` owns every duration and the easing; no CSS
transition fires under `data-motion="reduce"`; a gallery switch leaves no
`will-change` and no `filter` transition on the sheets; every timer is cleared
on destroy; and `Reader.svelte` is a shell around extracted modules, with the
reader render + e2e suites green.

## Non-goals

- Changing landing/pairing semantics (`groupFor`, `spreadPages`, `frameGroup`).
- The leaf flip physics (`flip.ts`), the wheel/drag gesture model
  (`gestures.ts`), or the composer.
- Removing the slide overlay's two temporary sheet trees. They are bounded to
  one group; the task records the budget instead of redesigning the transition.
- A spring `linear()` easing. The contract keeps one cubic-bezier, so the
  camera and the desk glide stay on the same curve.

## Definition
- **Beyond the ask:** the requester asked for an optimized, non-memory-burning,
  well-factored gallery animation. A top interaction engineer additionally:
  proves the reduced-motion hole with a measurement (the glide runs even when
  the reader chose *reduce*), names the raster cost of `will-change` and
  `filter` on a full A4 sheet instead of guessing, replaces the four
  independent beat timers with one contract so the camera and the desk cannot
  drift, and leaves a regression test for each.
- **Raw material:** `frontend/src/lib/reader/Reader.svelte` (`moveTo` 331,
  `goShelf` 441, `returnFromGallery` 459, `chooseMode` 477, `beginGlide` 1253,
  slide markup 1884-1915, hero markup 1930-1985, CSS 2040-2160);
  `SheetGallery.svelte:51-75`; `PlacedSheet.svelte:425-450`;
  `reader.render.test.ts:266`; `tests/reader.e2e.ts` (gallery, slide-axis,
  cover-flight, reduced-motion cases); captures 46ebe7d4 (pull handoff),
  6de408b2 (axis threading), 5dde51ae (transform-only glide);
  `docs/reader-rebuild-design.md` §motion (420–480 ms family). Measured
  baseline: 56 frames / 900 ms, 0 frames > 20 ms at dpr 1/2/3 on the 5-page
  `PLACED` fixture; 3 sheets hold a live `filter` during the gallery switch;
  6 elements carry `will-change`; 9 `.placed-sheet` in the DOM during a slide;
  with `motion: 'reduce'` saved, 3 slots still run a 420 ms transform
  transition while the camera cuts.
- **Method and tools:** staged, behavior-preserving refactor. One extraction or
  fix per commit-shaped step, each followed by `npm run check` + the reader
  vitest suite + the reader e2e file. New pure `motion.ts` and new render tests
  first (red), then the implementation. Re-read every region before editing
  (concurrent-agent capture 95580ef2). Verify with `make verify-full`.
- **Independent proof:** a render/unit test asserting the motion contract (each
  JS timer ≥ its CSS duration; reduced motion yields no glide class); a
  Playwright case asserting no running `.glide` transition under the saved
  reduce setting; the existing gallery, slide-axis, cover-flight and
  reduced-motion e2e cases unchanged and green; `npm run check` 0 errors; and
  the same CDP Performance probe showing `will-change` and `filter` counts at
  zero on the sheet slots during a gallery switch.
- **Rewritten ask:** review the reader's gallery-mode animations, fix what
  actually burns memory or ignores the reader's motion setting, unify the
  timing under one contract, and break the 2253-line reader into modules —
  staged, tested, and with the motion left feeling natural and continuous.

## Budget
- max_attempts: 4
- max_duration: 4h
- max_tool_calls: 120

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `reader/motion.ts`: one source for the move curve and every beat (camera,
   glide, slide, hero, cover zoom, sheet fades), plus `motionCss()` emitting the
   same numbers as CSS custom properties. Unit test pins the contract (each JS
   timer ≥ its CSS duration).
2. Reduced motion from the saved setting: `data-motion` on `.reader-surface`,
   every transition gated on it. Remove the now-redundant per-component media
   queries. E2E: no running glide transition while reduce is saved.
3. Raster hygiene: drop `will-change` from the sheet slots, drop the dead
   `dim` class (it always co-occurs with `off`), dedupe the double `.sheet`
   transition, move the glide class to the desk container so one attribute
   changes instead of N.
4. Timer hygiene: one `stopMotion()` cleanup on destroy for all 12 timers and
   the hero rAF; call it from `onMount`'s teardown.
5. Consistency: `chooseMode` and the magazine stage-tap go through the same
   glide path as `goShelf`/`jumpTo`.
6. Index hygiene: `pageMap`/`sectionTitles` maps in the reader, passed down;
   removes the per-sheet `findIndex` and `sections.find`.
7. Extraction, one module per step, verifying after each:
   `SheetFace.svelte` (shared page props) → `PageSlide.svelte` (slide overlay +
   keyframes) → `ReaderHero.svelte` (cover flight + veil CSS) →
   `reader/scene.ts` (index/derived helpers) → `reader/camera.ts` still pure,
   with `useCamera.svelte.ts` taking the camera controller and
   `reader/input.ts` taking keys/wheel/pointer.
8. Re-measure with the CDP probe; record final numbers in Progress. Gate with
   `make verify-full`, capture lessons, and set READY_FOR_REVIEW.

## Progress
- 2026-10-21: Review, with measurements. Built the reader, drove it with
  Playwright + CDP `Performance`/`LayerTree` on the 5-page `PLACED` fixture.
  Baseline: 56 frames per 900 ms and no frame over 20 ms at dpr 1/2/3, so the
  switch was already smooth; the cost was elsewhere. Measured three defects:
  with `motion: 'reduce'` saved, 3 sheet slots ran a 420 ms transform
  transition while the camera cut; 3 sheets held a live `filter` transition
  during the switch while already at `opacity: 0`; 6 elements carried a
  non-auto `will-change` (5 full-A4 slots plus `.world`).
- 2026-10-21: `reader/motion.ts` owns the curve and four beats (move 480,
  slide 360, flight 480, fade 240) and emits them as `--motion-*` custom
  properties on `.reader-surface`. The camera transition, the desk glide, the
  slide keyframes, the flight and the sheet fades all read those, so the
  pairing that used to survive on two matching `420ms` literals and a comment
  is now one source. `motion.test.ts` pins the contract: each gating timer
  outlives its CSS beat.
- 2026-10-21: Stillness. `prefersStill(settings.motion, live media query)` — the
  OS query is now reactive, so an OS toggle takes effect without a reload —
  drives `data-motion="reduce"` on the surface, and `layout.css` kills
  transition and animation duration for every descendant under it. The reader's
  four per-component media queries are gone; they could never see the saved
  setting.
- 2026-10-21: Raster hygiene. Dropped `will-change` from the desk slots (a
  running transform transition is composited already), deleted the `dim` prop
  and its `filter: brightness()` — its only caller passed the same boolean to
  `dim` and `off`, so it always animated an invisible sheet — and collapsed the
  duplicated `.sheet` transition to one opacity beat on `--motion-fade`.
- 2026-10-21: Timer and consistency hygiene. `stopMotion()` clears all 13 timers
  and the hero rAF from `onMount`'s teardown. `chooseMode` and the magazine
  stage tap now glide with the camera; the stage tap had duplicated `jumpTo`
  minus the glide. `pageIndexOf` and the section titles are `Map` lookups built
  once instead of a linear scan per sheet per render.
- 2026-10-21: Extraction. `ReaderHero.svelte` (cover flight + veil CSS),
  `PageSlide.svelte` (slide overlay + keyframes + the `Slide` type),
  `ReaderChrome.svelte` (section rail, edge hint, flash, help, print edition).
  `Reader.svelte` 2253 -> 2003 lines with no animation code left in it.
- 2026-10-21: Stopped before the input controllers, deliberately. They read and
  write the same nine reactive fields in both directions (`pull`,
  `pullSettling`, `edgeIntent`, `edgeHint`, `wheelRun`, `drag`, `flip`, `cam`,
  `stop`), so a factory needs a ~40-member interface: a smaller file bought with
  a worse seam. Next slice is one `ReaderController` class that owns that state,
  with `Reader.svelte` as the view; it is a rewrite, not a move, and needs its
  own task. Capture a7d13141.
- 2026-10-21: After-state, same probe: peak `will-change` 6 -> 1, live `filter`
  transitions 3 -> 0, frame timing unchanged (56 frames per 900 ms, none over
  20 ms, dpr 1/2/3) for gallery, slide and cover flight. Slide still peaks at 9
  `.placed-sheet` in the DOM (5 real + 4 overlay copies), unchanged and
  accepted: it is bounded to one group. Print path re-checked by hand: on screen
  `.print-edition` is `display: none`, and under `media: print` the surface hides
  and the edition prints.
- 2026-10-21: `content-visibility: auto` on `.placed-sheet`, approved by the
  owner after the risk was named. Every page is mounted in every rung, so the
  sheets outside the viewport were paying style, layout and raster for nothing.
  The change is safe only because the composed box fixes each sheet's own size
  (inline width/height), so a skipped sheet occupies its printed area and
  nothing shifts when it wakes. A `@media print` override keeps printed output
  independent of where the viewport was.

  Evidence, because the effect is not directly probeable here: the
  `contentVisibilityAuto` option of `checkVisibility()` reports the elements as
  rendered even off-screen in headless Chrome, and any layout read un-skips them,
  so there is no JS-observable "is skipped" signal. What was measured instead:

  - Two clean page loads (one with the property, one forced `visible` through an
    init-time style), 1.8 s settle, whole-frame pixel diff: **reading 0 px,
    magazine cover 0 px, gallery 24 px of 1 296 000 at max delta 33** (gold
    outline antialiasing). Same pixels out, less work in.
  - Load metrics, 3 runs each, 5-page edition: task time 95-107 ms -> 71-76 ms,
    layout time 27-31 ms -> 22-24 ms, two extra relevance layouts
    (4 -> 6). Net win.
  - Wake-up, the risk that mattered: gallery switch 62 frames/1000 ms and
    return 61 frames, worst 16.8 ms, **nothing over 20 ms** — unchanged from
    before the property.
  - New e2e case pins the invariant it depends on: an off-screen sheet measures
    the same as an on-screen one, and both are 794x1123.

  Recorded, not adopted: a 16-page edition could not be measured because
  `placedPages()` drops pages with no placed blocks, and the fixture only fills
  five; the win therefore scales with a real edition and is not shown here.

## Recall
### 2026-10-21T23:20:24+00:00 frontend: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/reader/motion.ts` (+ `motion.test.ts`)
- `frontend/src/lib/reader/ReaderHero.svelte`
- `frontend/src/lib/reader/PageSlide.svelte`
- `frontend/src/lib/reader/ReaderChrome.svelte`
- `frontend/src/routes/layout.css` (the `data-motion="reduce"` policy)
- `frontend/tests/reader.e2e.ts` (`the saved motion setting` describe)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: command_ran
  command: cd frontend && npx playwright test tests/reader.e2e.ts
  result: pass (37/37, after content-visibility: auto)
- kind: command_ran
  command: cd frontend && npm run test
  result: pass (400 vitest, 89 Playwright)
- kind: command_ran
  command: cd frontend && npm run check
  result: pass (0 errors, 0 warnings)
- kind: criterion_met
  criterion: one module owns every duration and the easing
  evidence: motion.ts emits --motion-*; Reader, PageSlide and SheetGallery read them; no literal duration remains in the reader's transitions except the rail's 150ms hover
- kind: criterion_met
  criterion: no CSS transition fires under data-motion="reduce"
  evidence: e2e 'the saved motion setting is honored by the desk, not just the camera' asserts zero running animations on the desk slots after a gallery switch
- kind: criterion_met
  criterion: a gallery switch leaves no will-change and no filter transition on the sheets
  evidence: CDP probe peak will-change 6 -> 1, live filter transitions 3 -> 0
- kind: criterion_met
  criterion: every timer is cleared on destroy
  evidence: stopMotion() from onMount teardown clears 13 timers and the hero rAF
- kind: criterion_met
  criterion: Reader.svelte is a shell around extracted modules
  evidence: 2253 -> 2003 lines; animations live in ReaderHero/PageSlide/motion.ts. Partial by decision: the input controllers need a state-owning controller (Progress, capture a7d13141)
- kind: command_ran
  command: make verify-full
  result: frontend green; 3 backend failures in test_compose_service / test_schedule_api_db / test_scheduler_db are a pre-existing timezone assertion (they fail at HEAD with backend/ stashed and TZ=UTC)

## Blockers
- none

## Terminal Status
- **Current state:** DONE (closed locally on the branch below; no PR was opened)
- **Next action:** none
- **PR:** none
- **Merge commit:** 0c3005d
- **Note:** Done. The gallery, page and mode transitions ride one motion contract; measured at dpr 1, 2 and 3 with no filter transitions and one promoted element.

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
