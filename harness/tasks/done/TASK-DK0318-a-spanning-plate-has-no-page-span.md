---
id: TASK-DK0318
title: "A spanning plate draws in the edition's tracks, because PageBox has no page span"
owner: "Dhruv Khatod"
branch: ""
base: "c69da9ca"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "layout"
depends_on: []        # ["TASK-DK0317"] (the per-page grid that made this visible)
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A device that spans the measure - a plate, a band, an index foot - draws across the page's own
columns, not across the edition's first page's tracks.

## Non-goals

- Any change to `PlacedSheet`, `pageGrid` or `sheetGridStyle`: those now resolve the page's grid
  (`TASK-DK0317`, `c69da9ca`), and this task is the missing *field*, not the drawing.
- The composer's device rules (`furniture.py`, the capacity agent's).

## Definition

**Reading.** `PageGeometry.pages[label]` states a page's `columns`, `gutterPx`, `contentWidthPx`
and `contentHeightPx` (`fromPlan.ts`, TASK-DK0310), and `pageGrid(edition, page)` resolves them.
But the plan's `grid` object carries **no `span`**: `PlanGrid` in `fromPlan.ts` reads
`columns, column_w, gutter, measure_w, characters` and the per-page geometry has no field for "this
device covers N columns". So the only span a placement can state is `grid.columns` (the whole
measure), and a plate that the composer placed across a *narrower* span still draws across all of
them - or, on a one-column page, across one.

**Assumptions.** (1) The span belongs to the placement, not the page: one page can hold a
one-column brief and a two-column plate. (2) The composer already knows the span - it charges rows
for a device that fills the measure, and it states `region.span` in the plan, so the field exists
on the *region* and not on the *grid*. (3) The drawing must read it, not re-derive it.

**Ambition.** Goal beyond the goal: no device quietly draws wider or narrower than the space the
composer measured it into.

**Rewritten ask.** Add the per-placement span to the geometry the reader draws from (a `span` on
`PageGeometry.pages[label]`, or `colSpan` per placement already stated by the adapter), and make
`PlacedSheet`'s device block use it. Record the plan field and the falsifier, then change the
drawing.

**Falsifiers.**

1. A spanning plate on a two-column page draws across both tracks (measured: its box width equals
   `2 x column_w + gutter`), and a device the composer placed in one column draws in one.
2. The adapter states the span the plan states, per device, and the plan's `grid.span`/region span
   agrees with the drawn tracks on every page of `long-read` A4.
3. No page gains a column: `drawn_columns` stays equal to `planned_columns` on all eight shapes.

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
