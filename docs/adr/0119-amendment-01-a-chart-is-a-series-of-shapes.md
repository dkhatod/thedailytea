# ADR-0119 amendment 01: A chart is a series of shapes, not a second primitive

- **Status:** accepted (owner-delegated to the manager, D218, 2 Dec 2026). Amends ADR-0119.
- **Date:** 2026-12-02
- **Deciders:** owner (ADR-0119, 1 Dec), manager (D218)
- **Related:** ADR-0119 (a chart is a primitive drawn from data), ADR-0122 and its amendment 01
  (`shape`, `ShapeSeries`), `contracts/page_draw.py::ShapeSeries`, `flow/draw.py`,
  `docs/drawing-vocabulary.md`.

## The change

ADR-0119 chose a `chart` primitive with a closed set of kinds (`flow`, `bars`, `stack`) drawn with
`d3-shape`/`d3-sankey`. It was accepted but **never built** (`grep chart` in
`contracts/page_plan.py` and `contracts/block_language.py` finds nothing). ADR-0122 then gave the
plan a general `shape` primitive. Two vocabularies for marks, one of them unbuilt, is exactly the
special-case growth ADR-0122 exists to prevent.

This amendment realises the chart **as shapes from data**:

- `ShapeSeries` (a style row) states where the numbers come from — an item row's `Measure` by
  `code`, or the item's `Metric` by name — and the geometry per mark (`ring`, `bar`, `tick`,
  with `start_px`, `step_px`, `gap_px`, `stroke_px`, `reverse`);
- the composer expands the series into concrete `ShapeGeometry` in the plan's own box, so a chart
  is computed in Python, where the facts are, and the reader draws stated marks and nothing else;
- a chart's labels stay `text` primitives, measured by the same type system, so the judge can read
  them.

No frontend dependency is added (the d3 pair ADR-0119 named is not needed), and the plan's
`PrimitiveType` gains only `shape`.

## Consequences

- One vocabulary draws a flow chart, a bar chart, a vinyl's grooves and a dial's ticks; a second
  consumer is a new set of rows, proved by the vinyl and the colophon chart.
- ADR-0119's "every chart has a headline" and "no legends, direct labels" survive as style rows
  and as the block that composes the chart, not as a chart-kind enum.
- A number a chart needs and the plan does not state remains a gap: the series reads facts, never
  computes a value the composer could not name.

## Alternatives considered

- **Build the `chart` primitive as ADR-0119 wrote it.** Rejected: a second mark vocabulary beside
  `shape`, and a closed kind set that a new chart form must reopen.
- **Draw charts in the reader with d3.** Rejected: the reader would compute, and the judge could
  no longer read the chart's numbers from the plan.
