---
id: TASK-DK0030
title: Reader mockup parity - home link, side tabs, dark panels
status: IN_PROGRESS
created: 2026-10-18
subproject: reader
---

## Goal

Close the three remaining visual gaps the reader named against
`docs/mockups/reader-lab.html`: the paper's name in the top left as a way home,
section tabs down the side showing where you are, and settings surfaces that stay
dark instead of sitting as white boxes on white paper.

## Non-goals

- No camera or gesture changes: the shelf cap is the only camera edit.
- No new settings: this is skin and navigation, not behaviour.

## Definition

- **What a professional would add that the request did not ask for:** the side
  tabs must also report *where you are*, not just jump — the mockup's rail lights
  the open spread's letters, so a click target and a position indicator are one
  control.
- **Raw material:** `frontend/src/lib/reader/ReaderToolbar.svelte` (dark bar,
  contents popover, settings popover, page tabs), `Reader.svelte` (`stop`,
  `activeLetters`, `framing`, `desk.groups`), and the mockup's fixed 12.5px bar
  with the paper name top left.
- **Methods:** keep the components prop-driven and pure where possible; verify
  with `npx svelte-check` and vitest, then in Chromium at 1440x900 against the
  placed sample.
- **What else shows it is right:** the browser — a click on a side tab lands on
  that section's first group, the title links to `/`, and no panel is
  paper-coloured.
- **The request restated:** "make the reader chrome look like the mockup: name
  top left as a home link, section tabs at the side, and no white boxes."

## Claims

- Settings and contents popovers are now dark (`--panel`, ink mixed with white),
  with `white/55` headings, instead of paper-coloured panels (`bg-(--paper)`).
- The shelf caps its fit scale at `SHELF_MAX_SCALE = 0.62`, so a one-page paper
  still reads as a zoomed-out contact sheet rather than a full-screen sheet.
- `npx svelte-check`: 0 errors, 0 warnings. 73 reader vitest tests pass.

## Blockers

Two asks remain and both need structure the bar does not have yet: the paper name
is not passed to the toolbar at all, and `activeLetters` is computed in
`Reader.svelte` but rendered without click handling. Browser verification of the
two landed changes is outstanding — the sample fixture has one section-start page,
which is exactly the case the shelf cap changes.

## Terminal Status

IN_PROGRESS
