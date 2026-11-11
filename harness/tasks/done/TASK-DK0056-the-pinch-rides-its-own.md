---
id: TASK-DK0056
title: The pinch rides its own beat, and the sample paper stops overprinting
status: DONE
branch: TASK-DK0053-reader-motion-contract
author: DK
created: 2026-10-21
---

## Goal

Zooming out of a fitted page into the gallery stops stalling. It lands on the
pinch's own beat instead of the page-turn beat, and the sheets it scales are
composited rather than re-rastered per frame.

Also: the sample edition stops printing stories on top of one another.

## Non-goals

The WAAPI migration of the glide and the leaf (TASK-DK0057). Any change to the
turn, slide or flight beats.

## Definition

- **Beyond the ask:** a professional would refuse to tune a curve before
  knowing which code path runs. Three attempts moved no numbers because the
  motion was not where it looked. The lesson is instrumental, not stylistic.
- **Raw material:** the measured pinch (150 frames, 93 sub-pixel, an 18-frame
  tail from 4.5 px/frame to 0.02) and the console trace naming the branch.
- **Method:** console trace on the real path, one probe per hypothesis, a
  before/after on the same probe.
- **Independent proof:** the same pinch probe before and after, plus 410 unit
  tests and 90 Playwright cases.
- **Rewritten ask:** make a pinch answer on its own, shorter beat, wherever it
  ends up, and show it in the frame numbers.

## Progress

- 2026-10-21: The trace showed the out-phase of a gallery pinch goes
  `zoomAround` -> `goShelf`, a rung change on `--motion-move` (480 ms), and
  that `zoomStop` swallows the rest of the gesture while it animates.
- 2026-10-21: Added `MOTION.zoom` (260 ms), `--motion-zoom`, `zoomBeat()` and
  `is-zoom`. Measured: 480 ms -> 250 ms settle, sub-1 px frames cut, worst
  frame 17 ms at dpr 1 and 3.
- 2026-10-21: The sample fixture over-stuffed its rows; stories printed up to
  221 px into a neighbour. Row budget now matches what each slot prints.
  Verified with a painted-over-neighbour probe: `[]`.

## Artifacts
- `frontend/src/lib/reader/motion.ts`, `commands/camera.ts`,
  `commands/navigate.ts`, `state.svelte.ts`, `Reader.svelte`,
  `src/routes/layout.css`, `src/lib/server/fixtures.ts`, `camera.test.ts`

## Claims
- kind: command_ran
  command: cd frontend && npm run test
  result: pass (410 unit, 90 Playwright)
- kind: criterion_met
  criterion: a pinch lands on its own beat
  evidence: settle 480 ms -> 250 ms, measured at dpr 1 and 3
- kind: criterion_met
  criterion: the sample paper does not overprint
  evidence: painted-over-neighbour probe returns []

## Terminal Status
- **Current state:** DONE (closed locally on the branch below; no PR was opened)
- **Next action:** none
- **PR:** none
- **Merge commit:** 0c3005d
- **Note:** Done. The pinch rides its own beat (250 ms out, 420 ms in) and the sample paper no longer overprints.
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
