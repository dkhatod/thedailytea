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
   data decision: `flow/measure/block_text.py` keeps the largest rung whose words fit the role's line cap at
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

## Addendum (14 December): the middle register

The amendment above gave the type front a display step, one band and an opening. The review of the
render it produced (`evidence/cover-hierarchy/ART-REVIEW.md`, native size beside a printed
broadsheet) found the middle act flat: **byline 13.5 px, standfirst 17 px, "Also today" rows 24 px** —
three things within a step or two of each other — so between a 64 px headline and body copy there
was no second step, and the eye fell straight from one to the other. Two smaller accidents stood
beside it: the label opened 24 px under the standfirst's last line (less than the standfirst's own
29 px leading, so it read as that paragraph's last sentence), and the page printed two hairlines
**37 px apart** — the lead block's closing rule and the opening band's own.

Three decisions, all data, and one seam:

6. **The middle register is the style's standfirst row.** A type front's opening prints
   `longread-standfirst` (20 px / 29 px, the text face) instead of `deck` (17 px / 25 px), and the
   lead's stated deck line takes the same row: one register, one rung, no size in the composer. The
   step is the rung under the display and two rungs over the body, which is the review's bar.
7. **A type front's cast group is its own two rows.** `cover-cast-row-type` prints its titles in
   `row-title` (16 px, phone 16.5 px) so the list sits *under* the standfirst rather than level with
   it, and `cover-cast-head-type` opens the group with its own rule and a band of air above it, in
   the paper's flag register (`cover-date`, 15 px caps, accent) instead of a 12 px caption.
   `cover_blocks.type_cast` picks `<block>-type` when the front sets its lead in type and the sheet
   states it; the pictured front keeps `cover-cast-row`/`cover-cast-head`, which is why its page one
   is unchanged (same plan, same png sha).
8. **One rule per seam, and the credit on the headline's foot.** `cover-opening-text` no longer
   prints a rule of its own (the lead block's rule separates the standfirst once), the type lead
   block's credit and rule glues drop to 0 so the credit hangs one stated step (24 px) under the
   headline, and a deck line the resolver refused no longer leaves its 10 px glue behind
   (`block_layout.TYPE_LEAD_PREFIX`). Page one now prints rules at y=168, 594, 771 and 1065 — each
   one opening a department — where it printed 168, 567, 604 and 1065: the gaps go from 399, **37**,
   461 px to 426, **177**, 294 px, so no two hairlines stand under one band of air apart.

Measured on `day-2026-12-01`, a4, at the same commit (`evidence/cover-hierarchy/after/`,
`before/register/`):

| | before | after |
|---|---|---|
| standfirst | 17 px / 25 px, 6 lines | **20 px / 29 px, 4 lines** |
| cast rows | 24 px (`cover-line-title`) | **16 px (`row-title`)** |
| rules on page one | 4, the closest pair 37 px apart | **4, the closest pair 177 px apart** |
| credit → headline foot | 48 px | **24 px** |
| standfirst foot → label | 24 px, no rule | **61 px, with the group's own rule** |
| rows printed | 3 of 4 (`fit.cover_row`) | **4 of 4** |
| band under the masthead | 53 px | **122 px** |

The last row is the cost, stated: the front keeps a minimum band, so the room the tighter register
freed went into the one band instead of a fifth sentence of the lead. Spending it needs a maximum
band (`fit.cover_short`'s vocabulary) or a cheaper paragraph refusal — not done here; the colophon
states `band_px` 122 so a reader can see the page's own answer.

**Falsifier.** `test_the_front_has_a_second_register_between_the_headline_and_the_body` reads the
three steps from the style and fails if the opening goes back to `deck` (17 px); on the composed
page, `test_also_today_opens_a_department_under_the_standfirst`,
`test_no_two_rules_on_the_front_stand_a_line_apart` and
`test_the_credit_hangs_off_the_headline_it_credits` failed on the numbers above before the change
and pass after it, and `test_the_pictured_cover_is_the_cover_it_was` (page one, part for part) never
moved.
