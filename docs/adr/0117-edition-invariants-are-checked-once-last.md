# ADR-0117: The edition's invariants are checked once, last, and never cost the reader a paper

- **Status:** accepted by the manager on the owner's grant (1 Dec 2026; DECISIONS-LOG D124).
- **Date:** 2026-12-01
- **Deciders:** art director (manager), on the owner's grant to approve ADRs
- **Related:** `curated-edition-design.md` §13 ("Every printed story is checked"), ADR-0088 amendment 10 (one ledger for
  every number), ADR-0113 §4 (`rhythm.repeat`), ADR-0116 (a crop is a shot), `flow/book.py`, `flow/more_entries.py::printed_ids`,
  `scripts/nightly_export.py`, `scripts/morning_review/`.

## Context

On 1 December the night's lanes found five defects of one kind. Each was a fact about the whole edition that no single
stage owned, so each survived until a person saw it:

- the phone's page numbers ran one ahead from page 17, because a desk's pages were renumbered after the folio was drawn;
- a story printed twice (the cover's pairing, then again in More) and a reading page printed a second story;
- a quarter of the morning review's pictures were empty frames, and nothing said so;
- a drop cap was drawn over the body text in one renderer;
- a crop cut the words of a picture whose words are its subject.

The design already states some of these as rules ("a story prints once", "a page other than the last is never more than
25 % empty"). A rule that is checked nowhere is a wish.

## Decision

1. **One place checks the edition, last.** After the book is composed and every derived mark is drawn (folios are drawn
   from the page's final place), one module (`flow/invariants.py`) checks a list of invariants. Each invariant is a row: a
   code, the measurement, the threshold (a style value where it is taste), and the words the morning review prints.
2. **The first invariants.**
   - `edition.folio_mismatch`: a page's printed number equals its place.
   - `edition.item_twice`: an item id prints once in the edition (the cover's pairing included; More never repeats it).
   - `edition.reading_page_foreign`: a reading page prints only its own article.
   - `edition.picture_missing`: every printed picture was drawn, or it is named.
   - `edition.dead_page`: a page other than the last is at most the style's empty share (25 % today).
   - `edition.glyph_overlap`: no glyph box intersects another text box (the drop cap and its lines included).
   - `edition.word_cut`: no printed crop cuts a word box of a picture whose lettering matters (ADR-0116, SC1's rule).
3. **Strict in tests and development; loud, never fatal, in the nightly.** Under tests and the dev route a violated
   invariant raises (`FlowError`, with the page and the numbers). The 05:30 nightly never withholds the reader's paper for
   one: each violation becomes a finding in the bundle, a sentence in the morning summary, and a mark on the review page
   ("do not judge this page's …"). The owner judges a page with its known faults named.
4. **A new invariant is a row plus a measurement**, never a new pass. A desk that needs an edition-wide guarantee adds one.

## Consequences

- The defects of 1 December become impossible to miss: each prints in the morning review by name.
- The 25 % rule and "a story prints once" stop being prose; the judge and the review read the same findings.
- The check costs one pass over the composed book; no stage changes its order.
- The nightly's behaviour is explicit: it always prints, and it always says what is wrong.

## Alternatives considered

- **Each stage guards its own output.** Rejected: these are facts about the whole edition (a renumbering, a second desk
  printing the same item); no single stage can see them.
- **Fail the nightly on any violation.** Rejected: the reader would get no paper over a page number. The paper prints and
  the review names the fault.
- **Judge findings only.** Rejected for tests: a finding is a number somebody must read; in tests it must fail.
