# ADR-0088 amendment 29: the main article

- **Status:** accepted (owner, 30 November 2026, 22:37 EST: "i approve")
- **Date:** 2026-11-30
- **Deciders:** owner (direction), manager (rulings), main-article lane (design)
- **Related:** TASK-DK0516, ADR-0088 (amendments 10, 12, 13, 26), design §13
  "The reading and watching direction (30 November 2026)", `docs/extension-seams.md`

## Context

The owner's complaint on a real morning: "we've fallen into the same issue I disliked before
which is no reading depth", and "there should always be one main article for the page at the
minimum". The measured paper agreed: 12 of 13 full features printed **zero** body words, and the
one that printed printed 456 of its 882. Three defects stood under that number:

- the budget priced an article's **source length**, not the cut the sitting buys, so a deep
  article never fitted a desk's room;
- the a4 suite's **preview grid** and the short-briefing fill grid took the lead's own story and
  the body left the page, which is how a4 lost every main the phone kept;
- the **depth check passed on an empty record**, so the loop reported six green days over a
  paper that printed no reading at all.

## Decision

We will treat a main article as one contract with four authorities, each in one place:

1. **A reading section opens on one main**, chosen by the editor, and a section with no article
   holding a legal cut prints as a briefing that **states why** (`main.no_legal_cut`).
2. **The cut is the unit**: `BodyCut` carries `start_block` (the story's first real paragraph,
   past a newsletter's sign-off and the chrome a page leaves at its head), the ordered endings,
   and the blocks it prints. No page re-derives an end from a paragraph count.
3. **One ending per main, chosen once, before the head that states its minutes**
   (`flow/openers.main_ending`), and **one printed-minutes figure** from the cut's prefix
   (`item_lengths.printed_length_of_cut`) feeding the byline, the tail, the desk line, the
   contents and the ledger.
4. **The opener is a row of style data**, read by the engine's one predicate language
   (`form_route.FormPredicate` over typed facts, including the measured picture: usable art,
   aspect, pixels, sharpness, focus), never a branch on a name. A row states the head block it
   opens in, the span a wide picture prints across, the initial it sets, and the share of the
   page its head may take before the row is **refused for room**. Every main states
   `main.opener` with the row, the measured values, the refused rows and their failed test.
5. **A picture is composition or it is nothing**: a wide honest picture spans the measure at its
   own pixels; a portrait owns a column; a demoted picture is a column figure with the prose
   beside it, never a half-width block with air next to it; a picture the rows refused for
   sharpness is never shown large. The loop's `empty_beside_picture` row measures that claim on
   the printed plan.

## Consequences

- **Named debt:** the folio copies the name the running head printed in a last pass. That is a post-pass, which the
  composition direction forbids; it is removed when page furniture becomes a region of the page's shape (page shapes, step L2.7).

### Positive

- The reading depth is measurable and measured: six days × two frames, 822–866 printed body
  words per main, each at its chosen cut; `main_depth` fails on an empty record.
- One number per claim: a byline cannot say `1 min read` over 840 words, because the head and
  the body read one ending and one counter.
- A designer changes the paper by editing rows: an opener's threshold, span, initial, head share
  and head block are data; a fifth direction is a row, not a function.
- The picture decision is stated, not implied: a reader (and the owner) can see why a still was
  not shown large.

### Negative

- The opener row set duplicates part of what L2's page shapes will express; the rows are shaped
  so L2 can absorb them (spans are column tuples, predicates are `FormPredicate`).
- `words_per_page` (a page's capacity, for the ending chooser) is a designer number that must be
  read off a proof; the fill rule stays red until that number is measured per frame.
- A refused picture can leave a page with no art at all, which the corpus's missing pictures
  (five of six leads) make visible.

### Debt

- The folio is aligned by a **post-pass** (`page_names.align_folios`) that copies the name the
  page's running head printed, because the head is stamped before the desk's own line lands on
  the page. The right owner is the stamp order itself; the pass dies when L2.7 gives pages one
  place to state their head and foot (W4, ruling 10).

### Neutral

- `main.opener`, `main.no_legal_cut` and `layout.cut.shortened` are structured reasons; their
  sentences are the style's (`words.json`).
