# ADR-0088 amendment 05: a cast of equals is answered by a crown the rank must buy

- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR); amended wording confirmed by the owner (19 December 2026, `curated-band-gap-fill-1-pass3`, see `docs/decisions.md`). Was: proposed (a draft — the owner merges it with the code)
- **Deciders:** the owner
- **Related:** ADR-0088 (the curated engine), `docs/curated-edition-design.md` §15 (the spread
  grammar and its judges), `backend/app/curated/critic/piece.py` (`equals`),
  `backend/app/curated/critic/rhythm.py` (`rhythm.equal_cast`, `cast_penalty`),
  `backend/app/curated/flow/crown.py`, `flow/settle/arrange.py`
  (`_search_crowned`), `harness-local/agent-workflow/evidence/dk0416/cast-handoff.md`,
  `harness-local/agent-workflow/evidence/dk0418/corpus.py` and `result.json`
- **Supersedes:** nothing. It answers a reading the engine could only state: the cast-of-equals
  cost recorded in `docs/curated-edition-design.md`'s known limits as one "the engine cannot
  yet pay".

## Context

The owner read the live day's News grid (19 November 2026) as "the eye hops among several
small, uneven blocks": a page whose pieces all stand at one size gives the reader no first
step, and the judge could not see it. `rhythm`'s hierarchy checks keyed on stills and titles,
and a grid of equal cells carries three of each, so nothing competed with nothing and the page
passed. Meanwhile the arrangement search's own measurement (the dead ends in
`evidence/dk0416/cast-handoff.md`) proved the charge was real but **inert**: the equal cells
are the desks' rundown rows in the pour, no arrangement or template candidate changes them,
and the one lower-cast candidate the search could compose lost a passing spread and 9900 px
of cost. `live`'s pp. 5-6 also looked equal but was not a cast — its defect is the named twin
stills — so the reading had to name a band, not a vibe.

## Decision

- **The reading (`critic.piece.equals`).** A page's pieces stand at one size when their areas
  are within `EQUAL_SHARE = 0.9` of each other; the band is the largest such set. A page is a
  **cast of equals** when it prints `MIN_EQUALS = 4` or more of them and no block is
  `DOMINANCE = 1.8` times the next. `rhythm` states that as `rhythm.equal_cast`, a **limit
  reason with the measured params** (`pieces`, `size_px`, `largest`, `next_largest`, `share`) —
  carried in `Spread.stated`, **never a failure**, because no arrangement of equal cells buys
  a crowning block (the dk0416 dead ends above: refusing the page would trade it for a shape
  the composer cannot print).
- **The charge.** `critic.rhythm.score` states a fourth number, minus the share of measured
  spreads that open on a cast (`cast_penalty`). The rank reads it **last**, after the pass
  share, the cost, the entry share and the clarity, so it is a tie-break: it never buys a
  passing spread and never reorders the paper.
- **The crown that pays it.** When the incumbent paper still carries the charge
  (`_search_crowned`, the search's third step), each department that prints a judged cast page
  is asked to crown the lead its equal form printed first — never a re-ranking, the item is
  read from the equal form's own primitives in document order. The crown is kept only when it
  clears the judged cast page, the cast charge does not rise, and the pass share does not fall;
  cost, clarity and the keys below the floor may pay (owner ruling 19 November, capture
  c6006dd9, quoted in
  `backend/tests/test_curated_crown.py::test_the_crown_is_kept_when_it_clears_the_floor_at_a_higher_cost`).
  The earlier strict-rank wording here (`trial_rank[-1] > rank[-1] and trial_rank > rank`,
  drafted from dk0418) was never the implemented acceptance and refused the p11 trade the
  owner's floor ruling made impossible; the reconciled guard in
  `flow/candidate_walk.py::crown_one_page` is the one the tree enforces. A refused crown leaves
  the equal form byte-identical.
- **The sentinel.** `templates.CROWNED_CAST` is a sentinel, not a template in
  `TEMPLATE_ORDER`: `deskflow._composer` reads it as "crown the first-fit page's lead", so the
  base template is chosen exactly as it would be without the sentinel, and the filler
  (`crown.CrownedFiller`) changes only the opener page's first band.
- **The two levers that keep the change spread-local** (the owner's ruling, and the 2x2 proof
  in `evidence/dk0418/levers.log`):
  1. every crown trial is scored at the incumbent's step (`pinned_step`), so a trial cannot
     re-pick the edition's scale and move pages the crown does not touch (unpinned, the trial
     moved pp. 3-5 as well);
  2. the crowned band is height-neutral: the lead's still draws at the full measure with its
     depth cropped to the equal band's own height, and the band keeps the equal form's second
     cell beside the headline as a **one-line brief** (`CROWN_BRIEF`,
     `_COMPANION_LINES = 1`), so the page holds the equal form's items and the department's
     later pages cannot reflow (without the companion, the live day grew 16 -> 17 pages and
     pp. 9-16 all moved).
- **The record.** The edition states the crown as `layout.desk_crowned`, naming **both** items
  the crowned band printed: the lead it crowned, and the companion whose brief was held to one
  line (`companion`, `brief_lines`). A cut the reader sees is a cut the record names.

## Consequences

### Positive

- Measured on the live corpus's 14 plans (`evidence/dk0418/corpus.py`, `result.json`, read
  under the earlier strict-rank acceptance before the owner's floor ruling): 3 crowns accepted,
  8 refused by the rank guard, 2 legacy casts named as left (their leads have no still to
  crown), and the other **11 of 14 plans byte-identical**. Every changed page sits inside its
  own crowned spread; no day changes page count. The crowned live day keeps 16 pages, holds 7 items on the crowned page, and the
  crowned spread answers every rhythm check. The captured `dk0418` evidence (`evidence/dk0418/corpus.py`,
  `result.json`, `levers.log`, and the `harness-local/agent-workflow/evidence/dk0418/` path) is not
  carried in this repository; these quoted counts are historical and uncheckable from the tracked tree.
- The judge's charge and the composer's trigger can never disagree about which spread it is:
  the crowned pages come from the judge's own reading (`score.cast_pages` ->
  `rhythm.equal_cast`), not from a second measure in the flow.
- A day the judge does not name composes exactly as before: the crowned pass never runs when
  the charge is zero.

### Negative

- The crowned page's second item prints one line of its brief instead of its full cell, and
  loses its meta line. The reason states whose words were cut and by how many lines
  (`companion`, `brief_lines`); a future style may widen the cell, but the cut is the price of
  the page's first step.
- A crown may pay cost or clarity below the floor: the live day's second cast (p11) is kept at
  a higher cost (100 -> 178 px) and lower clarity (0.7143 -> 0.5714) because the crowd limit is a
  floor (owner ruling 19 November, capture c6006dd9); the guard refuses only a crown that lowers
  the pass share (a passing spread) or raises the cast charge. The earlier strict-rank refusal
  of this trade is superseded by that ruling and recorded in `docs/decisions.md`.
- One more number in `score`, and one attribute on it (`cast_pages`), so the flow's judge
  contract is a function *plus* a reading. A typed judge protocol is a named follow-up.

### Neutral

- Reason codes are additive data rows (`rhythm.equal_cast` stated on the critic's reading,
  `layout.desk_crowned` on the plan's findings); the `Reason` shape is unchanged, so the
  global contract string stays `"1"` under amendment 04's compatibility rule (a field that
  defaults to the old behaviour does not move the contract version). The style's own version
  carries the new `crown-cell` and `crown-brief` blocks.

## Alternatives considered

- **Refuse the page (`rhythm.equal_cast` as a failure):** rejected — measured, no arrangement
  of equal cells buys a crowning block, so the failure would trade every cast page for a shape
  the composer cannot print (the dk0416 dead ends: the one lower-cast candidate loses a
  passing spread and 9900 px).
- **Re-rank the department so a bigger item leads:** rejected — the crown is the page's own
  lead, the item the equal form printed first. A re-ranking would invent a lead and move every
  later page.
- **A crown band without the companion cell:** rejected — the page holds one item fewer, the
  department grows a page, and every later page reflows (the lever-2 red: 16 -> 17 pages,
  pp. 9-16 moved).
- **Crowns at any scale the trial fills best:** rejected — an unpinned trial re-picks the
  edition's scale and moves pages the crown does not touch (the lever-1 red: pp. 3-5 moved).
- **Wait for a page shape that opens on one block by itself:** rejected — the pour's equal
  cells are the desks' rundown rows; the judge's charge is true today, and a paper that states
  a defect it cannot answer is a paper that stops improving.

## References

- `docs/curated-edition-design.md` §15 (the judges' four numbers, the crowned-cast record)
- `backend/tests/test_curated_cast.py` (the reading, the charge, the live day's crowned truth)
- `backend/tests/test_curated_crown.py` (the spread-local bar, byte-identity, the rank guard)
- `harness-local/agent-workflow/evidence/dk0416/cast-handoff.md` (the dead ends)
- `harness-local/agent-workflow/evidence/dk0418/corpus.py`, `result.json`, `levers.log`
  (the 14-plan bar and the 2x2 lever proof; not carried in this repository — the quoted counts are
  historical and uncheckable from the tracked tree)
