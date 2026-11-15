---
id: TASK-DK0031
title: A cap must not empty a paper
status: ABANDONED
created: 2026-10-18
subproject: composition
---

## Goal

A section with `cap: 20` and four eligible items must print four items. Today it
prints none.

## Definition

- **What a professional would add that the request did not ask for:** the
  invariant, written down — a cap may never cut below the number of items the
  edition printed, and a cut reason must name the limit it enforced (`cap: 20`,
  `kept: 4`), so "4 items lost to a cap of 20" is impossible to record silently.
- **Raw material:** the measured case — user `iiiiiiiiiiii`, layout section
  `latest` with `window 7d` and `cap 20`, 108 items of which 4 fall inside the
  window; editions 1 and 2 both `printed 0`, `cut_window 104`, `cut_cap 4`.
- **Methods:** a unit test on the pure pipeline first: four candidates, cap 20,
  expect four included and zero `cut_cap`. It will fail, and the failure names
  which of the two sites fires.
- **What else shows it is right:** recompose the same account and read the
  database: `printed` must be 4 and there must be no `cut_cap` rows.
- **The request restated:** "four items are eligible and the cap is twenty, so
  print four."

## Root cause (measured)

Neither candidate site. The rows come from `compose.py:376-395`: an item the
layout solver cannot place becomes a cut with `{section: <key>}` — identical to
the observed reason, including the missing block key.

The algorithm is correct there; the *plan* is not. A page has 37 rows, the solver
reserves `MASTHEAD_ROWS` 6 plus `SECTION_BAND_ROWS` 4, and the section's block
spans 12 columns. Each of the four items is a full-length article, so each needs
more rows than the 27 that remain, `plan.dropped` holds all four, and the paper
prints nothing. `compose.py:304` says it plainly: "Slice 3 places whole stories".

So the fix is story splitting — `TASK-DK0019-composer-slice-4a-split` — not a cap
change. Corrections to earlier notes: the payload key is `body`, not `blocks`
(my query looked for the wrong key and "zero blocks" was my error), the pipeline
cap at `pipeline.py:216` is correct, and block assignment accepts these items.

## Superseded candidates

1. `backend/app/services/compose.py:323-331` — items a section selected but no
   block accepted are cut as `cut_cap`. Its comment says the block is named, but
   the measured reason is `{"code":"cut_cap","params":{"section":"latest"}}`
   with no block key, so this site probably did not fire.
2. The selection cap inside `backend/app/composition/pipeline.py`
   (`CutReason.CAP`), where `len(included)` is compared against `spec.cap`. With
   four candidates and a cap of 20 this must not fire; that it apparently does
   suggests the cap reaching the comparison is not the 20 in the layout.

Also ruled out by measurement, not assumption:

- Not a scoping leak: no `profile_item_seen` row belongs to a non-owner, and no
  edition 1 carries seen cuts.
- Not the signup race: edition 2 was composed minutes later against a finished
  ingest and reproduced the identical result.
- Not old bodies: the four items are 2.6–8.2 KB `article` payloads.

## Terminal Status

IN_PROGRESS — the failing unit test is the next step.

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
