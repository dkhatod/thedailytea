# ADR-0065: Summary placements are pointers, not printings

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed (needs owner approval; drafted from the editorial study of 2026-11-09)
- **Date:** 2026-11-09
- **Deciders:** Dhruv Khatod
- **Related:** ADR-0062 (complete stories), `docs/page-contract.md` §4, TASK-DK0201,
  `scripts/composition_workbench/results.py` (`Segment.summary`),
  `scripts/composition_workbench/experiments/editorial_candidates.py` (`teaser`)

## Context

A reader's front page can carry a brief of a story that also prints in full later
in the paper. The owner describes this as the usual arrangement: *"for the
frontpage we have it explicitly set to provide briefs of the articles in this
section or the edition."* The brief is a lure. The story is what the reader gets.

Source coverage, the check that keeps the composer honest, walks placement block
ranges and requires each source block exactly once. A brief is stored as a block
range, so a brief of a story that also prints in full reports the opening as
**printed twice**. Today the only ways out are to omit the brief or to omit the
story, and both lose what the reader was promised.

The experimental composer hit this while studying adjacency: the only way to put
something beside a running story was to give a second story a bounded brief, and
the safety check read that as duplication.

## Decision

Introduce one placement kind: a **summary** placement.

- It prints clipped text (a headline, a source, the opening lines the reader's
  brief treatment already draws) and is *not* the story's printing.
- The story it names must still print in full, in source order, on some page of
  the edition. A summary never substitutes for the story and is never the only
  printing of an item.
- Source coverage excludes summary placements. Exactly-once applies to printings.
- A summary is capped and explained at composition time: at most one per page,
  never the same story twice in an edition, never the story currently running.
  The choice is recorded as a structured reason naming the measured rows that
  made it fit.
- The page contract is unchanged. A summary charges the same rows the brief role
  charges; it occupies a region like any other placement.
- **Where a summary sits is a paper setting, not this decision.** This ADR fixes
  the rule (a pointer names a story that still prints, and never costs one), and
  nothing about placement. In production a paper says where its summary blocks go
  through its own layout: a section block with `style: brief` (the shipped
  front-page rail) or `style: contents` (ADR-0045). A paper that wants neither
  deletes the block (`backend/app/core/papers.py`, `DEFAULT_LAYOUT`). The
  experimental composer reads its rail and teaser geometry from the profile it is
  asked to run, and only the `study-teaser` profile turns a teaser on at all.

## Consequences

### Positive

- A front page can brief the day's stories without breaking exactly-once.
- The reader sees what is coming while the paper still prints every story whole.
- A region that would end short can hold a pointer instead of air.

### Negative

- A summary prints clipped text and the reader draws no truncation marker yet, so
  a teaser can read like a short story rather than a pointer. Production briefs
  have the same property today; a marker is a separate, reader-visible change.
- Two placements now name one item, so any consumer that assumes one placement per
  item per edition must read `summary` first.

### Neutral

- Existing editions contain no summary placements and are unchanged.
- The rail is not implied. A paper with no brief block prints no pointers, and the
  reader-facing result of deleting the rail block is a front page with no margin
  line: one setting, one sentence, no code change.
- The experimental composer is the only implementation so far; promoting it to
  production needs its own task and a reader review.

## Alternatives considered

- **Omit the story, keep the brief.** Rejected: it contradicts ADR-0062 and removes
  offline reading the reader selected.
- **Report the duplicate and accept it.** Rejected as a standing rule: a check that
  fires on every front page stops being a check. It remains the stopgap for the
  study only.
- **A second, item-level representation of the brief (no block range).** Rejected
  for now: it duplicates the brief's measurement and leaves the drawing plan
  without an address. The placement kind is one field, not a second model.

## References

- `docs/page-contract.md` §4 (brief entry) and §6 (drawing plan)
- `scripts/composition_workbench/tests/test_study_teaser.py`
- `frontend/src/lib/reader/PlacedSheet.svelte` (brief look, no marker)
