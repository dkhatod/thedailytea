# ADR-0100 amendment 01: section defaults, their prices and their rows are style

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed (drafted with the code; a human merges it)
- **Date:** 2026-11-30
- **Amends:** ADR-0100 (`docs/adr/0100-sections-are-records.md`) §3, §4, §8
- **Related:** ADR-0088 amendment 23 (one form route seam), ADR-0088 amendment 30 (one row
  language for claims), `docs/style-authoring.md`, `docs/curated-edition-design.md` §13

## Context

ADR-0100 §4 stated that a section's **defaults** live in Python
(`editor/desk_records.py`) and that a record holds only what a reader changes. The code now
states every section default as a row in `styles/magazine/desks.json`: the id, the reader's
name, the format, the position, the claim predicates, the reason code, the templates and the
form routes. `editor/desk_plan.py` no longer holds `DESK_META` or `READING_DESKS`;
`editor/desks.py` no longer holds `DESK_IDS` or a kind ladder.

The same move reached the editor's prices. `editor/constants.POINTS` held what each measured
quality was worth (favourite 40, continuity 35, freshness 20, rarity 12, fit 10).
`editor/signals.score` called five functions in a fixed tuple. Now `bid_terms.json` states
one row per quality and its weight, and `score` reads the rows.

## Decision

1. **A section is a style row, defaults included.** `Style.desks` holds `DeskRecord` rows;
   `Style.formats` holds `FormatSpec` rows; `Style.desk_rules` holds the source claims.
   `Style.desk_ids()` derives the print order. The editor holds no section vocabulary.
2. **A price is a style row.** `BidTerm` states `term_id`, `measure` and `weight`.
   `editor/signals.MEASURES` names the five measurements; a row prices one of them. A
   measurement is code, a price is data. A bid term never states a new measurement.
3. **A format is a style row.** `FormatSpec` states `row_block`, `group_block`, `detail_key`,
   `costs_minutes`, `rows_across`, `printed_minutes`, `body_shape`, `module_block`,
   `module_block_narrow`, `group_by`, `group_label`, `group_label_none` and `group_count`.
   The composer reads the row; it does not branch on a format's name.
4. **Every refusal is one sentence.** A bad row raises `DeskRecordError` or `BidTermError`
   naming the file, the key, the problem, the allowed set and the fix. `docs/style-authoring.md`
   is the guide a reader follows, and each of its four worked examples is a passing probe.
5. **§8 reason codes are unchanged.** `desk.kind`, `desk.length`, `desk.claim`,
   `desk.fallback`, and the five signal codes print exactly as before. A row states which
   code it emits; it never states a sentence.

## Consequences

- A reader, or an art director, adds a section, a subsection, a cover family or a personal bid
  term by editing style files. The probe in `evidence/sections-records/probe/` proves it: red
  at base, green with four rows added, and the judge counts no engine edit (`FRICTION 0`).
- The three typed contracts (`contracts/desk_records.py`, `contracts/cover_families.py`,
  `contracts/bid_terms.py`) add 396 lines of validation and remove 401 lines of Python
  vocabulary. The net is +444 product lines and is recorded in the lane's evidence, not
  claimed as a saving.
- `contracts/style.py` crossed its 700-line ceiling. The cross-row checks moved to
  `contracts/style_rows.py`, which holds one responsibility: the refusals that need several
  parts of one style document at once. No budget was raised.
- A format row may now choose only between the page shapes the engine can draw
  (`BODY_SHAPES = ("program", "rows")`). A new shape is still code; a new format is a row.

## Not decided here

- Page shapes as data (the N-region shapes, the templates table) stay with the L2 lane.
- A section's settings picture (the reader-facing sheet) is unchanged by this amendment.
