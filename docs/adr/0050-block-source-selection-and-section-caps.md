# ADR-0050: Block source selection and section caps

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed
- **Date:** 2026-11-07
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0161, TASK-DK0162, ADR-0045, ADR-0046

## Context

A section's feed filtered its candidates before blocks chose items. A block could
not select a linked source outside that feed. A section cap also applied before
block assignment, so the first block could consume the whole cap even when the
reader authored several blocks.

## Decision

A block with a source selection may choose linked sources outside the section
feed. A block without a source selection inherits the section feed. Outside
candidates are eligible only for matching blocks. Source selection is not a
cross-section priority rule. A `matched_feed` reason identifies the block when
its source is outside the section feed.

For capped sections, reserve one eligible item per non-Contents block in block
order, then fill the remaining cap in block order up to each block's maximum.
Rank orders candidates within each block. An empty block consumes no reservation.
This applies when existing layouts are next composed; stored editions do not
change. Reservations select content, not page space: placement may still fail.

## Consequences

### Positive
- Authored blocks have a chance to receive content within a shared cap.
- A block can select a linked source without broadening every other block.

### Negative
- Existing capped layouts can select different stories on their next compose.
- A small cap or lack of page space can still leave a block empty.

### Neutral
- Full-story conflicts across sections keep their existing order. This decision
  does not change navigation pointers or introduce a new source integration.
- Page-space recovery and placement-aware claiming remain separate work.

## Alternatives considered

- **Rank all candidates before the cap:** simpler, but can leave an authored
  block empty while an earlier block takes every item.
- **Exempt explicit blocks from the cap:** rejected because the cap would no
  longer bound the section's selected content.
- **Reserve each block's entire maximum first:** rejected because early blocks
  can consume the cap before later blocks receive an item.

## References

- `docs/composition.md`
- `docs/composer-design.md`
- `harness/tasks/active/TASK-DK0161-design-section-openings-and.md` (retired; in git history)
