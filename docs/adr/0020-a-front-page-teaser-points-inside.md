# ADR-0020: A front-page teaser points at the story inside

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed
- **Date:** 2026-10-23
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0038 (the page contract), TASK-DK0039, ADR-0019 (a
  section finishes its stories), `docs/page-contract.md` §3, §6, §10

## Context

The front section of edition No. 1 holds a lead and a rail. The rail block is
authored `style: brief`, so its items printed as 9-row teasers: a headline and
six lines, clipped at a word boundary. The reader could open each item in the
item view, but the full text never printed anywhere in the paper. The paper
claimed every item its front section displayed, so the second section
(`latest`) selected nothing and printed nothing.

The requester's intent is the newspaper one: the rail is a **sneak peek**. A
front page is a shop window; the story itself is inside, on its own page, and
the teaser says where. The composer treated "the front section claimed the
item" as "the item is printed", which is true for a lead and false for a brief.

Three constraints shaped the change:

1. A teaser and its story are the **same item**. The reader's highlights and
   read state key on the item version, so the two placements must not be
   separate items.
2. The database enforced one placement per part:
   `UNIQUE (edition_id, item_version_id, part)`. The teaser and the story are
   both part 1.
3. A section's blocks share a band (ADR-0018). A long story waiting for its
   next page must not interleave with the next story in the same block; the
   first must finish.

## Decision

We will treat a brief or rail block as a **pointer**, not a claim:

1. **Selection.** Items placed in a `brief` or `rail` block are not marked
   claimed, not added to the edition's canonical-URL set, and not marked seen
   by this edition. A later section still selects them, and the selector prints
   them in full under its own heading.
2. **Identity.** A teaser and its story are two placements of one item in two
   blocks. The part-once index becomes
   `UNIQUE (edition_id, item_version_id, block_key, part) WHERE part IS NOT
   NULL`, so the parts of one story still cannot repeat.
3. **Numbering.** Parts are numbered per placement, keyed by
   `(item_version_id, block_key)`, so the teaser is `parts = 1` and the story
   gets its own sequence. The brief is never a continuation.
4. **The pointer.** After the paper is solved, a brief whose item has a full
   `lead`/`story` placement elsewhere stores that placement's first page in
   `continues_on_page`. The renderer prints "Full story on page B1" (a brief)
   rather than "Continued on page B1" (a continuing story).
5. **One story finishes before the next starts.** Within a block, a story's
   tail is drained before the next item that cannot share its band; a block
   beside it still shares the band. Without this the paper read B1 (story A
   part 1), B2 (story B part 1), B3 (story A part 2).
6. **Counting.** An edition's item count is distinct items, not placements: the
   masthead, the editions list and the nameplate count a teaser and its story
   once.

## Consequences

### Positive

- The paper prints every story it teases. Edition No. 1 recomposes to 15 pages:
  the lead on A1–A6, "Be outside for the sunrise" in full on B1–B2, "The states
  come for OpenAI" in full on B3–B9. Each teaser names its page.
- The front page stays a summary; the inside pages carry the text. That is the
  newspaper model the requester asked for.
- Items stay whole: one item version, one read state, one highlight anchor.

### Negative

- The paper is longer: 15 pages for 3 items instead of 6, and three stories
  share the printed area (the lead is 38%, down from 97%). That is the cost of
  ADR-0019 applied to teasers too.
- An edition with many rail teasers can grow past what a reader expected. The
  bound is `EDITION_PAGES_MAX = 24`, not the teaser count.

### Neutral

- A teaser and its full story can land on the same page when both are short.
  No pointer prints then (there is nothing to jump to), and the reader sees the
  same story twice on one page. Rare in practice; the fix would be to suppress
  the teaser when its story shares the page.

## Alternatives considered

- **Teaser as a reader pointer (the old behaviour):** the full text only in
  the item view. Rejected: the requester's intent is a newspaper, and the paper
  would never contain two of its three stories.
- **Print the rail items as ordinary stories on the front page:** rejected. It
  makes the front page a story page and loses the summary; the shop-window
  model is the point.
- **A separate synthetic "inside" section built by the composer:** rejected.
  The layout already has a second section; reusing it keeps the authored layout
  authoritative and needs no new section semantics.
- **Give the teaser a different `part` number to dodge the unique index:**
  rejected. `part` means position in a story; lying about it would break the
  renderer and the contract.

## References

- `docs/page-contract.md` §3 (continuation and the pointer), §6 (pictures)
- ADR-0018 (sheets are shared), ADR-0019 (a section finishes its stories)
- `backend/app/services/compose.py`, `backend/app/composition/layout.py`
- Migration `20261023_0900_0011_teaser_pointer.py`
