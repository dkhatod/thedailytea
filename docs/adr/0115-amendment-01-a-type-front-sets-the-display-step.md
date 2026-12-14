# ADR-0115 amendment 01: A type front sets the display step

- **Status:** proposed — needs the manager's acceptance before it is cited as law. The measured
  evidence is `harness-local/agent-workflow/evidence/cover-hierarchy/EVIDENCE.md`; the code and
  tests are in the same branch.
- **Date:** 2026-12-14
- **Amends:** ADR-0115 (the front matter has one author and the cover rank binds), §"a sections
  cover prints that hierarchy, not an inventory".
- **Related:** ADR-0121 (the page negotiates with its material), ADR-0107 (one token sheet),
  `contracts/type_spec.py` (`sizes`, `lines`), `flow/furniture/cover.py`,
  `flow/furniture/cover_step.py`, `flow/furniture/cover_air.py`,
  `flow/furniture/cover_opening.py`,
  `styles/magazine/covers.json`, `styles/magazine/tokens.json`.

## The problem

ADR-0121 amendment 01 let a cover drop a lead picture the run cannot serve and take its type
front. The front it took was not a front: on `2026-12-01` page one set the lead at **40 px** where
the pictured cover set the same words at **64 px**, left **eleven** bands of 51 to 73 px between its
blocks, and printed nothing under the headline, because the lead stated no deck.

The cause was a second, competing statement of the cover's type steps. `cover.py` held
`TYPE_LED_STEPS`, a map from a family name to a list of *blocks*, and each of those blocks carried a
single hard-coded step (`cover-title` 40 px, `cover-quiet-phone` 30 px). Two things followed:

- The map could only ever reach the steps someone had written into it, so the type front could not
  reach the display row the pictured cover uses — even though `tokens.json` already carried that row
  with the engine's own fit ladder (`cover-lead-title`: `sizes` 78/64/54/46/40, `lines` 3).
- The page-fit loop chose the step *before* the air was spent, so the spare height went into eleven
  gaps while the headline stayed at 40 px. The elastic quantity was sized first and the fixed point
  last.

## The decision

1. **A type-led family prints the display row; the step is the row's own fit ladder.** No list of
   alternate blocks and no size in code. `sizes` and `lines` (`contracts/type_spec.py`) make this a
   data decision: `flow/block_text.py` keeps the largest rung whose words fit the role's line cap at
   the block's measure, and `flow/furniture/cover_step.py` then keeps the largest rung whose *page*
   still stands with the lead's opening under it — "how big may this headline be" is answered by the
   style's ladder and the page's room together, never by a number written in the composer.
   `TYPE_LED_STEPS` is deleted, and the two block rows that existed only to hold its smaller rungs
   (`cover-lead-type-opening`, `cover-lead-type-opening-big`) are deleted with it.
2. **A type front breathes once.** One band between the masthead and the lead block, everything under
   it glued at the style's spacing, the closing furniture on the foot (`cover_air.one_band`, beside
   the rundown cover's `breathe` and the quiet cover's two fields). `spread` — a breath between every
   pair of parts — stays the pictured front's rule, where the picture is the mass that holds the eye.
3. **A type front prints a standfirst.** The lead's stated deck if it has one; otherwise its own
   whole paragraphs, and then whole sentences of the paragraph that would not fit, as many as the
   room holds (`cover_opening.compose(fits=...)`). The opening is composed for every type front, not
   for the `type-only` family alone, which is why the common `sections` day printed a bare headline.
   The `fits` callable is the page's own measurement: ADR-0121's "the material offers, the layout
   asks" applied to a cover's opening rather than a new budget in code.
4. **A short front spends its air before its story.** The page reserves its band and its stated
   steps; when that leaves no room for even one whole sentence of the lead, the front keeps the
   story and lets the air be squeezed (`one_band` reduces the step and the band as the spare allows).
   Measured on `fullstory-2026-11-16`: the strict reservation wanted 1059 px in a 1010 px room and
   refused the lead its own first paragraph; with the air yielding, the opening prints.
5. **The front states its design.** `layout.cover.type_led
   {family, step, bands, band_px, deck}` on the plan's findings, with `step` and `band_px`
   **measured on what the page printed** rather than asserted.

## Consequences

- **Positive.** The same words are set at the same size whether or not a photograph arrived, so the
  paper's hierarchy stops being a function of the picture cache. `2026-12-01` page one becomes: a
  64 px lead (the pictured front's own step), one 53 px band under the masthead, the lead's `TL;DR:`
  and two further paragraphs as a 6-line standfirst, and the same three "Also today" rows. Zero
  slack, `finding` unchanged.
- **Positive.** The step now steps *down* instead of the block demoting: a seven-line
  `fullstory-2026-11-16` title keeps the largest size that fits three lines (46 or 40) instead of
  falling to the compact block. `cover.headline_max_lines` still reads as the belt to that braces and
  is proposed for deletion here (§"What this amendment does not do").
- **Negative.** A page with more room than story now has one *deep* band rather than many shallow
  ones, and a band deeper than the style's own deepest step (48 px) is not stated as anything yet.
  Measured on `2026-12-01` the band is 53 px on a4 and 3 px on the phone, where the story is asked
  for first and the air yields; both pages are full.
- **Neutral.** No contract's shape changes: `CoverFamily`, `CoverStyle` and `TypeSpec` are untouched,
  so the plan's `schema_version` does not rise and a stored plan validates and draws as it did. The
  pictured cover is byte-identical (plan for plan, part for part —
  `test_the_pictured_cover_is_the_cover_it_was`).

## What this amendment does not do

- **`cover.headline_max_lines` remains.** With the ladder in place the demotion it triggers is a
  no-op on a4 and phone for the shipped style (the compact row's own step is the ladder's floor), so
  the field is a second owner of a fact the token states. Removing it is a `CoverStyle` shape change:
  raise the style's schema version and delete `styles/magazine/rules.json`'s row in the same edit.
  Proposed, not done here.
- **A front whose lead has no body** still gets an empty opening. Its band then takes the whole spare.
  Naming that as a short page (`fit.cover_short`) is the quiet cover's vocabulary and would be honest,
  but the flag needs the case that proves it; not added.
- **A cast row is still dropped by a line cap, not by the room** (`fit.cover_row` on this day: 1 of 4,
  two lines). That is the cast's own rule and out of this lane's scope.

## References

- `harness-local/agent-workflow/evidence/cover-hierarchy/EVIDENCE.md` (before/after plans, renders,
  the two proofs, the falsifier)
- `harness-local/agent-workflow/evidence/no-picture/SELF-REVIEW.md` (the read that named this defect)
- `docs/curated-edition-design.md` §12.2 (the cover's law), §15 rules 9, 10 and 13
