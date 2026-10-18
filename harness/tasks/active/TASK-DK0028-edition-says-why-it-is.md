---
id: TASK-DK0028
title: An edition says why it is thin
status: IN_PROGRESS
created: 2026-10-18
subproject: reader
depends_on: TASK-DK0026
---

## Definition

- **What a professional would add that the request did not ask for:** the paper
  states the *proportions*, not just a headline number — printed of pool, and
  which reason took the rest — so a one-page edition is legible instead of
  looking broken.
- **Raw material:** `editions.cut_window_count` and `cut_seen_count` (there is
  no `cut_count` column), the detail payload in
  `frontend/src/lib/api/editions.ts`, and measured editions where 104 items were
  cut outside the window against 0–1 printed.
- **Methods:** a pure `describeCuts(printed, cuts)` in `plan.ts`, unit-tested
  first; mapping in `adapt.ts`; one sentence in `Colophon.svelte`'s "How this
  edition was made".
- **What shows it is right besides me:** the count in the sentence must equal
  `edition_items` plus the two cut counters from the database, checked against a
  real edition.
- **The request restated:** "when a paper is short, the paper itself says how
  many items it had and what removed them."

## Claims

- `describeCuts` returns null when nothing was cut, counts the pool as printed
  plus cuts, and uses singular/plural correctly (3 new vitest cases).
- The detail payload carries only `cut_window_count` and `cut_seen_count`, so
  the total is their sum and no third counter is invented.
- 265 vitest tests pass; `npx svelte-check` reports 0 errors, 0 warnings.

## Blockers

None. Not yet seen in a browser: the sample fixture carries no cut counters, so
the sentence appears only on an edition the composer cut.

## Terminal Status

IN_PROGRESS — awaiting the composer-side window decision that makes the line
worth reading.
