# ADR-0115: the front matter's numbers have one author, and the cover's rank binds

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed
- **Date:** 2026-12-01
- **Deciders:** manager (gate 22), on D36, D40, D45
- **Related:** ADR-0088 (the curated engine's contracts), ADR-0111 (a grid is a row),
  `docs/composition-engine.md` (structured reasons), gate 21 §3b, gate 22's census

## Context

Gate 22's census searched the curated flow for one fact with two authors (set 20 §5, set 21 §5,
unchanged since). It found three, plus one decision the fit law made possible:

1. **The printed-item count.** `flow/furniture/covers.py` counted features + rundown rows + the
   rows inside the desks; `flow/furniture/page_words.py` counted features + rundown rows again for the
   cover's `edition.items` when the ledger was silent. The two disagreed by every desk brief a
   day prints. The words copy was also unreachable in practice: `Keyed` is falsy only when its
   text is empty, and `edition_words` always states the ledger's `edition.items`.
2. **"Does this day print a contents page."** `flow/book.py` answered
   `not quiet and (desks or features > min_features)`; `flow/furniture/page_build.py` answered
   `features > min_features` for the cap on the cover's own feature list. A quiet day that held
   more features than the floor would have printed a cover list nowhere near the truth; a desk
   day with few features could have listed features the contents page also listed.
3. **"Where does this ink end."** Five rules asked `max(y + height)` and each wrote the
   expression: `critic/art/off_page.py`, `critic/fill.py`, `critic/geometry.py`,
   `critic/piece.py`, `critic/grid.py`.
4. **The cover the paper wears.** `covers_for` ranked every admissible cover by the row's
   `precedence` (D36), but the fit search was free to print a weaker cover for a cheaper page:
   11-30 and 12-01 named the picture lead and printed the contents cover. Gate 21 §3b offered
   option (b) *after* the fit law landed; it has (d9da2049).

## Decision

We will state each of these facts once and read it everywhere.

1. `flow/furniture/covers.py::printed_count` / `brief_count` are the day's size. The cover's own
   measures, the quiet day's floor and the contents rule read them. `words.py`'s second sum is
   deleted.
2. `flow/furniture/covers.py::has_contents(style, plan)` is the contents-page rule. The book
   decides the page from it; the cover caps its own feature list from the same answer.
3. `critic/geometry.py::deepest_ink` is where a set of printed things ends. Each rule keeps its
   own scope (a page, a cell, a piece, a band) and reads the shared arithmetic. `Box.bottom`
   stays the one author for a box's own foot.
4. `flow/axes.py`'s `cover_layout` axis offers **only the strongest admissible cover**. The rank
   chooses the cover and the fit law decides whether it prints, inside its own family (its type
   steps, its compact block). A weaker family never replaces a stronger one for a cheaper page.
5. A pairing line that does not print is a fact the plan states: `flow/feature_sections.py::
   _hand_back` emits one `pairing.returned` reason per returned pairing, and
   `book.compose` merges it into `PagePlan.findings`.

## Consequences

### Positive

- A number printed twice cannot disagree with itself; the desk paper's item count has one sum.
- The cover the reader sees is the cover the style's precedence chose, and the reason it did is
  on the plan (`layout.cover_admissible`).
- A plan reader (the review page, the colophon, a future index) can tell a printed pairing line
  from a returned one, and knows where the returned items print.

### Negative

- The cover axis spends one trial instead of up to three, so up to two compositions of the
  allowance go to the form and lead axes. Measured on the four real nights: page count, finding
  count and total slack are unchanged, and page one is byte-identical; nine page crops on 11-30
  differ only by an uncached picture's placeholder.
- A cover whose own family cannot print no longer falls to a lesser family through the search.
  The fit law's rungs and the family's type steps are now the only fallback, which is the trade
  D40 and D43 asked for (fallback before hard stop).
- The judge's cover key can no longer change the cover: with one candidate it ties, so the one
  judge keeps its say on form and lead only (`critic/rhythm.py::score`, amendment 16 §6, which
  this decision amends for the cover alone). An owner who wants the editor to choose among
  admissible covers needs a new mechanism, not a wider axis.

### Neutral

- The contents rule's two copies agreed on every input the shipped style allows (quiet floor 2 <
  `min_features` 4 = `COVER_LINES` 4, and a desk day always prints the contents page), so that
  collapse moves no byte. It is structural.

## Alternatives considered

- **Leave the duplicates and add a test that they agree.** Rejected: an equality test between two
  copies is a test of the copies, and the copies are what drifts.
- **Give the words path the `Keyed` count and keep the fallback.** Rejected: the branch is
  unreachable, and a dead branch that computes a number is where the next fix will land.
- **Make the rank bind by weighting `precedence` into the edition cost.** Rejected: the cost's
  weights are provisional and owner-unruled (`critic/badness.py`), so a rank hidden in a weight
  would be a second, invisible rank.
- **Keep the cover axis offering every cover only when the strongest cannot fit.** Rejected as
  the same order-of-operations mistake D40 stopped: the axis cannot know fit before composing.

## References

- `harness-local/agent-workflow/evidence/integration-health/REDS-80a9dbbf.md` (the census)
- `harness-local/agent-workflow/evidence/integration-health/EXIT-SET22.md`
- `DECISIONS-LOG.md` D36, D40, D43, D45
