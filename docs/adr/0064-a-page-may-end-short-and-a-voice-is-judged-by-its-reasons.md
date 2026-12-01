# ADR-0064: A page may end short, and a voice is judged by its reasons

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed
- **Date:** 2026-11-08
- **Deciders:** Dhruv Khatod (owner, aligned in session), Dhruv Khatod
- **Related:** TASK-DK0201, TASK-DK0200, `docs/editorial-direction.md`,
  `docs/paper-page-design.md` rules 4, 5, 6 and 11

## Context

The experimental composer enforces a set of absolute rules that predate the
art-direction work in `docs/editorial-direction.md`. Three of them conflict with
the direction the owner has now approved, and the conflict is measurable, not
theoretical:

1. **A page that ends more than a quarter of a sheet short is refused**, whatever
   the material. When the next block genuinely needs more rows than are free, the
   refusal produces no valid page, so the planner spends a *last-resort* page on
   the same material. On the harbour corpus this produced a nine-page paper with
   two last-resort pages at 7 and 21 rows, and 85% fill, where the material
   supported eight pages.
2. **The judge fails any plan that used the last-resort device**, whatever the page
   became. A page the composer deliberately gave to a poem, or to a wide quiet
   sheet, fails the verdict by the device's name alone.
3. **Fill is gated at 92% of the rows offered.** With rule 1 removed, a page whose
   next block cannot fit prints short on purpose and the gate fails the paper for
   doing the right thing with its material.

The owner's direction also asks for "a bold gesture, a readable paper", where a
quiet page "is not a failure". An absolute refusal of a short page is the opposite
of that instruction.

## Decision

**A page may end short, and must say why.** The composer records
`{kind: page, code: short-for-material, params: {free, capacity, page}}` on a page
whose foot it could not fill because the next block needed more rows than the room
left. The rule that remains absolute is narrower and still enforced: a page may not
end short when a remaining block *could* have fitted — that is the composer's
fault, not the material's.

**A voice is a decision the paper can lose.** The material chooses a look
(`voice.choose`), and the edition is then composed in each candidate voice and
scored on fallbacks, unexplained short pages and fill. The soundest paper prints,
and when the material's voice loses, the page records
`{kind: voice, code: voice-did-not-print}` with the look it wanted. A disagreement
is visible on the wall rather than hidden in a palette.

**The last resort is judged by its reason.** The fallback check fails a page only
when the last-resort device printed it *and* the page states no reason. A page with
a reason is a design decision the paper made.

**Fill is reported, not gated.** Rows are material-bound; `cells` and the reason
rule catch the waste that matters. The number stays on the wall and in the packet
so a curator can watch it over time.

Two drawing decisions ride with this, because they are the same question — *does
the page print the rows the plan charges?*

- **The front page's capacity is the whole sheet.** `top_rows(1)` already offsets
  the content below the masthead, and `capacity_for(1)` subtracted the masthead a
  second time, so a lead stopped at row 33 of a 39-row sheet with six rows of white
  beneath it on the page the reader sees first.
- **An opening plate earns its column.** A plate box stretched to its lead's height
  while the picture was capped at fourteen rows held ten rows of air that the plan
  counted as printed. A picture at 900 px or wider now fills the column it opens
  (its crop is the front page's gesture); a smaller picture keeps its own box and
  the sheet is honest about the hole.

## Consequences

### Positive

- The composer always has a move; a page can no longer be refused for being
  honest about its material.
- A short page is explainable on the wall, in the packet and in a task's evidence,
  because the reason travels with the page.
- An edition's voice is falsifiable: a look that cannot print a sound paper is
  recorded as not printed, which is the measurement the next rung needs.

### Negative

- Fill on the affected corpora reads lower than before (harbour 93%, mixed kinds
  89%) because the number is now honest about pages the material could not fill.
- Two new reason codes enter the vocabulary, and every surface that renders reasons
  must know them (`scripts/composition_workbench/experimental/terms.py`).

### Neutral

- Production composition is untouched: this ADR governs the experimental planner,
  its judge and its wall. `docs/page-contract.md` continues to describe what the
  reader draws.

## Follow-up

- `TASK-DK0201` ticket: the two measured clips (harbour page 3 rail, page 6) remain
  open; charging the source line was tried and reverted because it reflowed every
  boundary without closing them.
- Make furniture a row quantity, so "how tall is this headline" is measurable and
  the orphan and hierarchy rules stop being approximations.
