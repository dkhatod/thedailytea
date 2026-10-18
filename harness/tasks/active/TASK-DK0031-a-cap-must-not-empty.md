---
id: TASK-DK0031
title: A cap must not empty a paper
status: IN_PROGRESS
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

## Two candidate sites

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
