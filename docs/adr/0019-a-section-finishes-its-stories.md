# ADR-0019: A section finishes its stories

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed
- **Date:** 2026-10-20
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0038 (the page contract), TASK-DK0039, ADR-0018 (sheets
  are shared), `docs/page-contract.md` §3–§4, `docs/composer-design.md` §5.1

## Context

The page contract (TASK-DK0038) treated a section's declared `pages` as a hard
bound: the composer printed those pages plus one jump, and when the budget was
spent it cut the story at the last whole paragraph with the foot line *"The rest
of this story is in your reader"*. That fixed a real failure — edition No. 1
printed 13 pages for 3 items — but it made the cut a mechanical consequence of
the layout rather than a decision about the paper.

The real causes of edition No. 1's 13 pages were two: a rail block authored
`style: brief` printed as a full article in 7 parts, and the section's
`pages: 1` was ignored for continuations. The brief bound fixes the first. The
second is the question this ADR settles.

A proper newspaper finishes a story. It spends pages on it and jumps the tail
inside ("continued on A3"). It does not stop a 2 500-word essay mid-sentence on
page 2 and call the paper finite. The reader's finite promise is about the
*edition*, not about a fixed page count: one edition has a beginning and an end.

## Decision

We will treat a section's `pages` as a **floor, not a ceiling**. The composer
grows a section's pages until every reading unit it holds has finished.

- A story continues, at full width, for as many pages as it needs. There is no
  per-section jump limit.
- The **edition** is finite: `EDITION_PAGES_MAX = 24` is a hard ceiling. Only at
  that ceiling is a story cut, and only there does the foot line print. The
  ceiling is a safety bound against a corrupt or enormous item, not a design
  tool; a real edition reaches it by having 24 pages of content.
- The edition states its page count (`A1 of 6`, and the nameplate's story and
  source counts), so the reader sees the promise the paper made.
- A **brief** and a **pointer** stay atomic: they are bounded units, not
  stories, and the page contract's line maxima still apply to them. The rail is
  a sneak peek; it is not shortened by this decision.
- `pages: null` (the dynamic section) keeps its meaning: as many pages as the
  content fills. With this ADR, `pages: 3` means "this section starts a paper of
  at least three pages", not "this section may not print four".

## Consequences

### Positive

- No "to be continued in your reader" on a healthy paper. A story ends because
  its text ended.
- The page count reflects the content, so a week with one long essay is a
  feature paper and a quiet week is a short one.
- The layout's `pages` stops being a trap: a reader who writes `pages: 1` gets a
  one-page *minimum*, not a truncated lead.
- One rule enforces both finiteness and completeness: content ends, so the paper
  ends.

### Negative

- The page count is no longer predictable from the layout alone. A compose that
  used to produce a fixed 2 pages may now produce 6. The edition's frozen
  geometry and page count still make a past edition stable; only new editions
  change.
- A 2 500-word lead dominates a short paper. The contract reports one story's
  share of the printed area, and a 5-of-6-page lead is honest rather than
  hidden.
- Compose time and storage grow with the content, bounded by the 24-page
  ceiling.

### Neutral

- The foot line and `display.truncated` remain in the model, used only at the
  ceiling.
- `pages` remains in the layout JSON, so old layouts load unchanged.
- The `section_page_budget` violation becomes `edition_page_ceiling`.

## Alternatives considered

- **Keep the declared pages as a hard bound and compact the story.** Rejected:
  it stops a story mid-sentence, which is neither a newspaper nor an excerpt. A
  compacted story needs a deliberate end mark, and the reader still cannot tell
  what was lost without opening the item.
- **A per-paper switch between "compact" and "finish".** Rejected for now: two
  modes double the composer's contract and the page contract's test surface for
  a choice the content already makes. If a reader wants a fixed page count, the
  right knob is a per-section page *cap* with a stated cut reason, which is a
  later decision.
- **No ceiling.** Rejected: a corrupt payload could ask for a 5 000-page paper.
  The composer must fail small, and 24 pages is already generous for a personal
  paper.

## References

- `docs/page-contract.md` (continuation, page budget, the foot)
- `docs/composer-design.md` §5.1 (the grid, as built)
- ADR-0018 (sheets are shared)
- `backend/app/composition/page_contract.py`, `layout.py`
