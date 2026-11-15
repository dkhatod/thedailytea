---
id: TASK-DK0030
title: Reader mockup parity - home link, side tabs, dark panels
status: ABANDONED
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

## Decided semantics (reader's own words)

"Turn the page" means the magazine is **one place and you flip through it**, and
it only applies to a two-page spread. So the control is now shown only when
`pace === magazine && pages === 2`; in newspaper pace, or with one page per stop,
the reader moves across the paper instead and the choice would mean nothing.

Still to build for that promise: the flip itself. Today a turn is the same camera
transition as a slide, so a magazine spread moves rather than flips. It needs a
flip animation keyed on the mode, and a browser check — the last two attempts to
verify motion in Chromium failed on my own selectors, so no motion claim is made
until one run shows intermediate frames.

## Blockers

Two asks remain and both need structure the bar does not have yet: the paper name
is not passed to the toolbar at all, and `activeLetters` is computed in
`Reader.svelte` but rendered without click handling. Browser verification of the
two landed changes is outstanding — the sample fixture has one section-start page,
which is exactly the case the shelf cap changes.

## Terminal Status

IN_PROGRESS

## Abandoned
Abandoned 2026-11-15: expired composition direction; any code it left goes at plan step 9 (owner approved archiving; manager call on the reviewed-but-unmerged files).
