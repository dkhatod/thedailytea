# ADR-0135: Article cards and extracted repeats

- **Status:** proposed
- **Date:** 2026-12-04
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0547, ADR-0121

## Context

A feature card could remain on the preceding story's page because it did not state the
item it belongs to. The next story's identified body then moved to the next page. A
separate source extraction repeated the same opening paragraph in two adjacent blocks.
The wall also centered a sparse sheet and its heading within its available room.

## Decision

A feature card states its item's identity, so the existing page ownership boundary
keeps it with its own story. The source-body cleaner removes an exact adjacent copy of
a long paragraph and states `duplicate_paragraph`; it preserves short refrains and
separated repetitions. It uses the existing 12-word self-repeat floor. A wall starts
at the top of its offered box, with its unused room below the sheet. A picture whose
lettering must be kept whole offers the aspect of its whole frame. A wall does not
print a zero-minute total when the total is unknown.

A short briefing offers only its own desk's items for its optional grid. The pour does
not share a page across stated desk boundaries, and a read's More band takes only its
own desk's items. A suite too tall for the body box is refused with a structured reason;
the desk's normal flow keeps its stories. Page-end work updates the slack record after
placing its own furniture.

## Consequences

### Positive
- Page ownership can distinguish a story's card from neutral page furniture.
- The cleaned body records a narrowly identified extraction repeat.
- A sparse wall's heading remains at the reader's expected starting edge.

### Negative
- An author could deliberately repeat a long paragraph immediately; the source does
  not distinguish that intention from an exact extraction duplicate.
- Anchoring a sparse wall does not itself fill the remaining page.

### Neutral
- A stated exception to a page-fill guard must not discard an article's ending.

## Alternatives considered

- **Force all pages under a single slack limit:** rejected; it can discard article
  endings and does not account for a page's role.
- **Remove all repeated paragraphs:** rejected; it would erase deliberate refrains.
- **Change column splitting alone:** rejected; it does not give the card an owner.

## References

- [The page negotiates with its material](0121-the-page-negotiates-with-its-material.md)
- `backend/tests/test_curated_feature_card_ownership.py`
- `backend/tests/test_curated_adjacent_body_repeat.py`
- `backend/tests/test_curated_wall_head_position.py`
