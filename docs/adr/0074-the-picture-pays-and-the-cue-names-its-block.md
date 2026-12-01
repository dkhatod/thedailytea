# ADR-0074: the picture pays, and a cue names the block it sends you to

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

> **Repeat-image history:** item 6 is superseded by accepted
> [ADR-0075 amendment 03](0075-amendment-03-image-repeats.md); its implementation is pending.
> This notice does not change the status of this ADR's other decisions.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed — needs the owner's acceptance with the code it describes.
- **Date:** 2027-01 (S2, after the S1 review's second pass).
- **Deciders:** the owner (acceptance; Q20 and Q21 in `harness-local/answers.md`), the slice pass
  that found the pair.
- **Related:** ADR-0073 (the printed page is the witness), ADR-0070 (a body prints only when it is
  whole), ADR-0072 amendment 01 (vocabulary). Code: `backend/app/composition/intent/`
  (`pagination`, `plan`, `ledger`, `report`, `segments`), `scripts/slice/surface/slice.js`,
  `scripts/slice/probe-dom.mjs`.

## Context

Two approved rules met at one page break and each passed its own test.

`long-read`'s phone front ends mid-paragraph (block 5) and page 2 opened with the deferred lead
photograph, then printed the rest of block 5: a sentence with a photograph inside it.
`image-heavy`'s phone front did the same with block 4. The ledger exempted the state in prose —
the two halves "need not be adjacent because a deferred picture may print between them" — because
the front page's reserve lets the page keep filling after the picture defers, so the same break
could defer the picture *and* continue a paragraph. The measured DOM carried both defects.

Three smaller ones came from the same review: the split was re-joined with single spaces and the
ledger normalised both sides before comparing; the out-cue asked whether the page's *own* piece
continued, so a page that ends one story and starts another printed no cue at all; and the
fragment rule (`<12 chars`, no sentence-ending punctuation) could not catch `I.`, the text that
motivated it.

## Decision

1. **Nothing prints between two halves of one continued paragraph.** Where the next page opens on
   a paragraph's tail, the tail prints first and a waiting picture follows it. The picture pays: it
   can travel one page further, and it can print below a paragraph tail, which is cheaper than a
   photograph inside a sentence.
2. **The ledger refuses the state instead of exempting it.** `_compare_continuity` reads the drawn
   order of the plan and of the snapshot and reports `ledger.continued-interrupted` /
   `ledger.drawn.continued-interrupted` with the block, both pages and the interrupting block.
   `_join_continued` keeps pairing the halves (that is how one block is counted once) and no longer
   calls the separation legal.
3. **A split is a slice of the source.** The renderer cuts at a source offset and each half is
   `source[:offset]` / `source[offset:]`; the offset is stated on both pieces
   (`data-split-offset-utf16`, `split_offset_utf16`) **in UTF-16 code units**, the unit of a
   JavaScript string index, and converted once in the ledger (`cut_in_characters`). The ledger
   compares each half with its own slice without normalising whitespace
   (`ledger.drawn.split-mismatch`, `ledger.drawn.split-offset-unstated`, and
   `ledger.drawn.split-unit-boundary` for an offset that falls inside a surrogate pair and so
   names no character).
4. **An out-cue belongs to the material that continues** (owner's Q19). The destination is resolved
   from the block that continues on the next page (`jump_out_block`), the drawing states it
   (`data-jump-block`), and the check compares the drawn block with the plan's and with the blocks
   the destination prints (`page.cue-target-mismatch`, `-missing`, `-unstated`).
5. **A short block is classified, never refused.** One predicate in `segments.py` returns `marker`,
   `sentence`, `fragment` or `uncertain`, with source element evidence winning over text shape; the
   rows ride the Contract (`short_blocks`) and the plan. Nothing prints differently.

6. **A repeated image inside one article is a separator, not a picture** (owner's Q23). A publisher
   drops one image into a long piece to break it up, and the same asset comes back as the article
   goes on; the reader meets a divider, not a second photograph. So it is *not* a duplicate picture
   that a rule excludes — it was never content. `segments.find_separators` decides on
   `terms.asset_identity` alone (no shape test, no adjacency test, no photo-set exemption) against
   the images that have **printed**, records `separator.repeat` with `block`, `identity` and
   `first_printed_at_block`, prints the first occurrence, and claims no boundary: the space
   collapses. A separator never reaches the picture floor, is never counted in picture accounting
   (`accounting()` counts it as no source block, so `printed + excluded = source` still holds), and
   can never be the plate (`plate.separator`). The rule this replaces — furniture-shaped, between
   two text runs, never in a photo set — printed the same divider at `image-heavy` blocks 31 and 55
   and flipped its answer between passes, because its shape test was measured from a render.
   **Superseded in part by ADR-0075:** identity is no longer evidence on its own. A repeat prints,
   and a later occurrence is suppressed only on positive evidence — a divider `alt`/`role`, or a
   stated thin wide strip.
The plan draws the paginator's placement order (`Page.blocks`), not a source-order sweep of the
page's ranges: a set of runs cannot say whether the picture or the tail comes first.

## Consequences

### Positive

- The reader never meets half a sentence across a photograph, and the ledger can say so.
- A split that changes an NBSP, a double space or a curly quote is a named finding rather than a
  normalised match.
- A mixed page tells the reader both where they came from and that what they are reading goes on,
  and the cue's target is a block a check can compare.
- `I.` and `II.` are named as marks with the count visible, without inventing structure.

### Negative / costs

- A deferred picture can travel two pages, and can print below a paragraph tail. Both are recorded
  by `pagination.picture-deferred`, with the numbers that decided it.
- Two new fields travel through the artifacts (`jump_out_block`, `short_blocks`), so a stale plan
  or a stale snapshot is more clearly stale: the DOM round must be re-probed after this change.
- The drawn page's text for a *piece* of a continued paragraph is now compared untrimmed, so the
  probe records it untrimmed. Any other consumer of `text` sees the same trimmed value as before.

## Not decided here

- **Presentation of a mark.** `I.` prints as a stray numeral between the disclosure and the drop cap.
  Classification is not a typographic decision; the count is the evidence a later decision needs.
- Whether a *page with no material* (a picture alone) should print an out-cue. It prints none
  today, because `identity` is empty and the rule reads material.
- Inline markup. The surface draws a block's text as a text node, so there are no inline elements
  to split across a line — only characters. The `<em>` in the fidelity test is the six literal
  characters of that string: it shows that characters survive the cut, not that styled markup does.
  `test_the_surface_draws_text_as_text_so_a_split_has_no_inline_elements_to_cut` is what keeps the
  distinction honest.
- **A separator that appears once.** Detection is identity-based, so a divider image the publisher
  used only once stays a picture: it is laid out, counted, and may be chosen as the plate. Telling it
  apart needs a classification test beyond identity, and the owner is deciding whether to add one.
  Until then a single fake image is named in a pass report rather than guessed at.

## Test

`make verify-fast`, plus the focused tests named in each commit. Falsification: the front-fill
counterexample asserted the old order (picture first) and now asserts the tail first; a mutation
that puts a block between the halves is refused on both artifacts; flattening an NBSP, collapsing
whitespace or dropping the literal characters `<em>`/`</em>` is refused; a mixed page that continues
prints both cues and names the continuing block, one that ends prints none; `I.`, `Go.` and
`Following` classify differently; an emoji before the cut, after it and on it reconciles, and an
offset that falls inside a surrogate pair is refused by name; a divider-backed repeat is
recorded as `separator.repeat`, prints its first copy, closes the space, adds nothing to the picture
accounting, and cannot become the plate; a repeat with no divider evidence prints and is recorded as
`picture.repeat-kept` (ADR-0075).

Not proved: the renderer's own cut is proved by `probe-dom` on the next measured round, not by a
unit test; no frozen snapshot carries an NBSP or a double space, so item 3's fidelity rests on the
test; and the six pages the review captures still need their pixels.
