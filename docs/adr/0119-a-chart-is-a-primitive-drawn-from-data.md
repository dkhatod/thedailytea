# ADR-0119: A chart is a primitive the engine places and the reader draws from data

- **Status:** accepted by the manager on the owner's grant (1 Dec 2026; DECISIONS-LOG D139). The owner asked for charts
  and welcomed libraries for them.
- **Date:** 2026-12-01
- **Deciders:** owner ("visual graphs … so even a general user can understand what happened"), art director
- **Related:** `contracts/block_language.py` (`PrimitiveType`), `contracts/page_plan.py` (`Primitive`), ADR-0117 (findings),
  ADR-0088 am.10 (the ledger), `flow/furniture/colophon.py`, the mock `harness-local/review/colophon-direction-2026-12-01/charts.html`.

## Context

The colophon must tell a general reader what happened overnight: how much was published for them, what the editor chose,
where the reading time goes, and the edition's rhythm. Every number already exists (the ledger, the plan's findings, the
desk plan). The block language can draw text, lines, rules and pictures, but not a flow, a bar or a curve. Drawing a chart
with rules and boxes would be a post-pass in disguise.

## Decision

1. **A new primitive type `chart`.** It carries a chart kind from a closed set — `flow` (sources → desks → printed, More, left
   out), `bars` (one bar per member, in order), `stack` (one stacked bar) — and its data rows `{label, value, group}`. The
   engine places and measures it like a picture: it owns a box, and its labels are measured text.
2. **Every chart has a headline.** A one-sentence statement of what happened, from the data, in plain words (words.json).
   The chart proves the headline. Labels are direct; there are no legends.
3. **The reader draws it** with `d3-shape` and `d3-sankey` (ISC and BSD licences). Colours are the style's desk inks;
   type is the style's faces. Print and phone draw the same data in their own box.
4. **Data only.** A chart reads the ledger and the plan's findings. A number the chart needs and the plan does not state
   is a gap, recorded in `EXTENSIBILITY-GAPS.md`, never computed in the reader.
5. **`SCHEMA_VERSION` rises by one**; the closed `PrimitiveType` set gains `chart`.

## Consequences

- The colophon becomes a page a general reader understands at a glance; later desks (Sunday's week in review, a sport
  table) reuse the same primitive.
- One frontend dependency pair, small and standard. The renderer stays a drawer of stated data.

## Alternatives considered

- **Charts from rules and boxes.** Rejected: no curves, and the shapes would be hand-made per chart.
- **Render charts to images in Python (matplotlib).** Rejected: the type would not be the paper's, and a picture of text
  cannot be measured or read by the judge.
- **A general SVG primitive.** Rejected: it opens a drawer for anything. A closed set of chart kinds keeps the engine honest.
