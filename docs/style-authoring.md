# Style authoring

You do not write Python to extend a paper. Edit files in `backend/app/curated/styles/magazine/`; most rows are validated when the paper loads, and a bad format, claim, field or word row stops the load naming the file, key, allowed values and fix. A style change is data: a form, negotiation or style mechanism needs two proofs — change data alone changes the paper, and another desk or source uses it with data alone.

## Files

- `desks.json` — sections, their formats, and source claims that route an item. A desk's `wall` row is typed by `backend/app/curated/contracts/wall_spec.py::WallSpec`: its `row_floor_share` (default 0.62, refused at load unless 0 < share <= 1) is the share of a row's own height below which the contact sheet refuses to squeeze the row and prints its frames in the band; it is distinct from `size_floor`, which compares the shortest screen with the tallest.
- `covers.json` — covers a day may draw.
- `bid_terms.json` — what the editor pays for one measured quality. Seven measures: favourite, continuity, rarity, freshness, fit, art and breadth (`backend/app/curated/editor/signals.py`).
- `words.json` — every reader-facing word. A row naming a `name_key`, `detail_key` or `label` absent here is refused at load.
- `faces.json` — shipped typefaces, the role each fills, its licence.
- `mood.json` — the day's tone (three numbers a shape may read). The engine does not measure a mood; rows state values.
- Page parts (for example a native-title spine) are rows checked against `page_parts` data and the style loaders.

## Packs

A net-new desk or style variation can live as a data-first pack under
`backend/app/curated/packs/<id>/` instead of editing the magazine fragments: run
`make compose-ext ARGS="new desk <id> --dir <packs-dir>"`, edit the pack's rows, then
`make compose-ext ARGS="check <id>"` and `preview <id>`. Packs merge through this loader,
carry a frozen identity and a preview fixture, and never hand-mirror rows; see
[composition packs](composition-packs.md). The installed example is
`backend/app/curated/packs/essays`.

## Worked extensions

The tests under `backend/tests/test_curated_*` prove each extension path; the shapes are:

1. **A subsection or new section** — add a desk row in `desks.json` with id, name key, format and claim rules; words are rows in `words.json`.
2. **A cover family** — add a cover row in `covers.json` with its format and eligibility.
3. **A bid term** — price one of the seven measures in `bid_terms.json`; a signal whose needed fact is absent cannot claim it.
4. **A face** — add a face row with family, role, licence and file; licence notices ship beside the fonts.
5. **A mood** — edit `mood.json`; no implicit measurement exists, so an authored row is the value.
6. **A page part** — add the part row and the style data it reads; the plan records a structured reason.

Owner boundaries: never put a sentence the reader reads outside `words.json`; never hardcode a designer value in engine code; every choice names its knob in a structured reason. Settled page numbers and form policy live in `styles/magazine/rules.json`; drawing primitives in [drawing vocabulary](drawing-vocabulary.md); art law in [art direction](art-direction.md); picture contract in [picture facts](picture-facts.md).

## See your work

Run the engine's own probes described in [composition-engine-operating](composition-engine-operating.md) rather than trusting a load. A style change is proven when a real page renders it and the neighbouring desk still renders unchanged.
