# ADR-0088 amendment 06: a page is a staged grammar, and the reader's path is law
- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: proposed (a draft — the owner merges it with the code)
- **Deciders:** the owner
- **Related:** ADR-0088 (the curated engine), ADR-0088 amendment 05 (the crowned cast, and the
  stated-not-failed precedent), `docs/curated-edition-design.md` §12.4 (space and the heft law),
  §12.9 (the reader's path), §15 (the spread grammar, the staged grammar, the judges, the round's
  judge), `backend/app/curated/flow/page_templates.py` (`Spine`, `TILE_SPINE`, `CELL_SPINE`,
  `BRIEF_SPINE`), `flow/spine.py` (`SPINE_HOLE_PX`, `MAX_FILL_ROWS`), `flow/screening_room.py`,
  `flow/exhibit.py`, `flow/settle/arrange.py` (the crowd floor's acceptance test), `critic/fill.py`
  (`CELL_HOLE_PX`, `cell_holes`, `checkerboards`, `counterpoint`), `critic/piece.py` (`group_id`,
  `COMPOUND_STEMS`), `critic/rhythm.py` (`STATED_CODES`, `CAST_CODE`),
  `harness-local/agent-workflow/evidence/dk0416/` (the dead ends), `evidence/dk0419/` (the
  floor's cost), `evidence/r10-lane2/census.json` (the exhibit census), `evidence/r10-bar.json`
  (the bar as measured), capture `76ee20bd` (the heft law), capture `c6006dd9` (the crowd floor)
- **Supersedes:** the one-dimensional band stack and its alternating (TILE, BRIEF)/(BRIEF, TILE)
  stride. Nothing else: §15's dominance, two-size and one-kind rules still stand, and amendment
  05's crown still pays the cast charge.
## Context
Round 10 began on two readings of the drawn page, both the owner's: the eye "hops" and "darts
everywhere" along a checkerboard, and a caption set inside a picture group splits that group's
field. The code agreed, and the diagnosis named three defects.

1. **The stride was the checkerboard.** A template was a one-dimensional list of bands at a
   two-cell stride. When the cells measured differently the short one was padded with dead air:
   a 196 px tile beside a 60 px brief is a 136 px hole under the brief. No band could fill the
   other half without mixing two kinds inside one band.
2. **`rhythm.run` punished a cohesive group.** It counted the items inside a plate or a filmstrip
   as a run of one kind, so a picture group failed the rule that exists to stop monotony. The
   group is the unit; the item was the wrong unit.
3. **The Watching desk sold a grid, not a program.** It printed equal cells and a brief row
   beside every thumbnail, but a video states no standfirst, so a 200 px hole opened beside a
   306 px still. A grid also ranks nothing, and the desk's product is its rank.

The owner ruled the answers on 19 and 20 November: a staged grammar that follows the day's
material, and an eight-rule reader's path for the body pages. The round measured its own failing
form first. Folded into the pass share, the new readings collapsed the corpus: the fullstory day
fell from 13 pages to 11 and its pass share from 0.40 to 0.25 (the recorded dead end in §15; the
same lesson as `evidence/dk0416/`, where refusing a cast page traded it for a shape the composer
cannot print). So the readings state, and the composer obeys the floor where the page is chosen.
## Decision
- **The Spine is the grammar.** A page is at most three regions. A region is one or more
  columns; a column is a stack of zones of one kind. Columns flow independently and stand on one
  shared datum: the tall column sets it, the short column takes whole further rows of its own
  last zone's kind, copyfitted, until it stands within `SPINE_HOLE_PX = 48` of it
  (`flow/spine.py`). A stride is now one spine repeated (`stride=(TILE_SPINE,)`), so a grid reads
  as a grid only where it is full. The phone linearizes the columns into one order. *Check:* the
  fill judge states each column's fill and the widest empty band (rule 13's target is three body
  lines); a column that stops more than 48 px above the datum is a hole, and a hole is a defect
  anywhere on the page.
- **The (TILE, BRIEF)/(BRIEF, TILE) zig-zag is deleted, and named as a defect.** The alternation
  is removed from the template table, not tuned. `critic.fill.checkerboards` names a page whose
  two-cell bands alternate the still's side (`rhythm.checkerboard`, a stated reading), and the
  round's bar for it is zero. *Check:* `zig-zags` 0 across the round's 13 days (the bar below).
- **The Law of Modular Purity.** Kinds mix between regions, never inside one. A region is one
  kind and one rhythm; a plate, a filmstrip and a suite are one compound mass, read once and
  judged once, keyed by `group_id`'s stem before the first colon (`exhibit:`, `strip:`,
  `plate:`). A compound mass is exempt from item-level `rhythm.run`; a region that prints two
  kinds fails. *Check:* `critic.piece` keys the mass so no item-level rule reads its parts as a
  run, and a region of two kinds is a defect at review.
- **The Screening Room.** The Watching desk's page is a program, decided by its material. Rank
  one takes the marquee, as a still at its own aspect or as the type marquee when the still is
  refused or stands below `MARQUEE_ASPECT = 1.3`; the rank never demotes it to show someone
  else's picture. Every other video prints as one numbered row at the full measure,
  `02 · the title · the creator · its length`, never cut. A video never enters an article's brief
  block, because a video states no standfirst. *Check:* the marquee is rank one and carries
  `play`; every slate row is numbered and spans the measure; no video prints in a brief or a row
  summary.
- **The Exhibit.** A picture group prints as one contiguous plate, and the trigger is a fact,
  never a guessed theme: a featured story with three or more of its own stills still undrawn, or
  a suite where one desk holds three pictured items that share a creator id or a series id. The
  plate is one rectangle of parts (a 422 px anchor and two 212 px details, 12 px gutter) with
  numeral badges and a keyed index rail, so no text fragments the visual field. The edition's
  drawn registry records every file the plate drew, so the body never prints one again. *Check:*
  `exhibit.staged` names the trigger on a trigger day and prints zero on a quiet or pictureless
  day; the phone linearizes the plate; the census states why every eligible item declined.
- **The feature-well stage.** One per edition, interior, never the cover and never the last page.
  The stage's tint is the style's, so one law prints two papers: each Look stages in its own
  temperature. `layout.stage_tint` names the stage and its page. *Check:* a second stage in one
  edition is a defect; a tint on the cover or the back page is a defect.
- **The critic's four eyes state; they do not fail.** `cell_holes` names dead air inside a cell
  past `CELL_HOLE_PX = 48`, `checkerboards` names the zig-zag, and `counterpoint` names a dense
  page that faces an anchor page; all three are limit reasons in `Spread.stated` and charges at
  the end of the rank (`hole_penalty`, `zigzag_penalty`, `counter_penalty`), so no clearer page
  is bought with them. The fourth eye, the compound group, is the keying that lets a plate or a
  suite be read as one mass at all. The failing form was measured and rejected: it collapsed
  the corpus (13 pages to 11, the pass share 0.40 to 0.25). *Check:* no page is refused for any
  of the four; the rank's last keys are the charges.
- **The crowd floor is absolute, and it acts where the page is chosen.** Four or more
  equal-weight unranked pieces never print (`MIN_EQUALS = 4`, `EQUAL_SHARE = 0.9`, from
  amendment 05's `critic.piece.equals`). `rhythm.equal_cast` states the page; `flow.settle.arrange`
  refuses a candidate that carries it, so the violation is never a candidate rather than a
  failure the search pays for with passing spreads. The trade the floor forbids is the p11
  trade: no page buys a spread by printing a crowd. *Check:* no printed page carries four equal
  unranked pieces; the arrangement search never returns one.
- **The reader's path is eight rules** (§12.9), judged on the page plans and on the drawn page,
  at a4 and on the phone. 1. **Entry:** one item takes the entry at 1.8 times the page's median —
  the same 1.8 as §15's dominance rule, one law, not two — and `Spread.entry` names it; across
  the corpus `[r10 completion measures: N]` pages hold it. 2. **Path:** one reading order, column
  by column; no block asks the eye to cross a column twice. 3. **Grid:** paired rules align
  across the gutter within 4 px. 4. **Crowd:** the floor above; `[r10 completion measures: N]`
  cast pages remain. 5. **Stagger:** a block steps one baseline from the block above it, or
  starts a new aligned row; a half step is a defect. 6. **Rhythm:** no more than two image-led
  items run consecutively in a column, and every picture carries its credit. 7. **Tail:** the
  last item ends one to three body lines above the footer, and nothing prints below it; the
  deepest fragment measured this round is `[r10 completion measures: N]`. 8. **Split:** a page
  that cannot comply re-arranges or splits across pages; it never emits the violation. *Check:*
  the rhythm, grid, fill and perceptual judges each state their number above.
- **The heft law.** A hole is a defect anywhere on the page, and density must never overwhelm.
  The datum is the column's foot less the stated breathing budget (`FILL_SHARE = 0.92`), not the
  last line: a column ends within a line or two of the datum, and nothing packs past it to prove
  the page is full. The reference is the approved mockup's composed air (capture `76ee20bd`); the
  fill ladder closes a hole to the datum and never through it. *Check:* the fill judge states
  each column's fill and the widest internal band; on the live day the edition printed
  `[r10 completion measures: N]` pages, and its worst internal hole was
  `[r10 completion measures: N]` px.
- **The record.** The plan names the archetype and the fact that dispatched it. A staged exhibit
  states `exhibit.staged` with its trigger; a stage states `layout.stage_tint`; the four eyes and
  the crowd floor state their reasons. A cut the reader sees is a cut the record names, and the
  reason shape is unchanged: `{kind, code, params}`.
### The bar that falsifies the round
Round 10 is judged on 13 days at a4 and on the phone. These are the numbers that falsify the
decision, not a target to tune:
| measure | bar | round 10 |
|---|---|---|
| completeness | 100% | `[r10 completion measures: N]` |
| `titles_cut` | 0 | `[r10 completion measures: N]` |
| `meta_cut` | 0 | `[r10 completion measures: N]` |
| zig-zags | 0 | `[r10 completion measures: N]` |
| `contested` | 20 or fewer | `[r10 completion measures: N]` |
| rhythm pass, live-refetched | 0.60 or more | `[r10 completion measures: N]` |
| rhythm pass, heavy | 0.60 or more | `[r10 completion measures: N]` |
| `exhibit.staged`, quiet and pictureless | 0 | `[r10 completion measures: N]` |
The bar reads the same page-plan primitives the composer writes, so it asks for no frontend
contract break. A round that misses a row reports the miss; it does not lower the row.
## Consequences
### Positive
- The stride's hole is gone rather than hidden: a band can no longer pad its short half, because
  a column owns its own foot. One tile faces two or three briefs, not one brief and a hole.
- Each new shape has one owner: `spine.py` measures a spine and nothing else, `program.py` builds
  the marquee and the slate, `exhibit.py` builds the plate, and the page keeps its plan, foot and
  copyfit. Each asks the page through a narrow interface, so the two shapes cannot drift apart.
- The archetype is dispatched by a fact, so the record and the check cannot disagree about which
  shape the page took, and a quiet or pictureless day stages nothing.
- On the round's corpus: `[r10 completion measures: N]` Screening Room pages,
  `[r10 completion measures: N]` Exhibit plates, `[r10 completion measures: N]` Spines.
### Negative
- A stated rule cannot stop a page. The four eyes and the crowd floor are enforced by the rank
  and by the search's candidates, so a future template that can print a checkerboard no
  candidate avoids would reach the page as a measurement, not a refusal. The bar is the guard.
- A plate spends the page's picture budget: the registry forbids a second draw, so a day with
  several three-still stories stages one plate and the body loses the others' stills to rows.
  The trigger is deterministic, but it is a trade.
- An archetype printed as a skeleton is a hole with a name. Each must be poured to its datum,
  and the fill judge is the only thing that says so.
- The stage prints as the Look's own ground on the desk's marquee page (`deskflow._stages`
  chooses the page), so the paper shows the stage before the plan states a `layout.stage_tint`
  row. The record name is the design doc's; the reason row is the named follow-up. The check
  that a second stage is a defect is a review reading until then.
- Two shapes, one law: the phone linearization is written by hand in each shape, so a change to
  a column's order can leave the phone order stale. The box check and the phone pages guard it;
  they do not prove it.
### Neutral
- Reason codes are additive data rows (`rhythm.cell_hole`, `rhythm.checkerboard`,
  `rhythm.counterpoint`, `exhibit.staged`, `layout.stage_tint`). The `Reason` shape is unchanged,
  so the global contract string stays `"1"` under amendment 04's compatibility rule. The style's
  own version carries the new blocks (`watch-marquee`, `watch-marquee-type`,
  `watch-program-row`, the plate's frames and badges, the spine's foot rule).
- `SPINE_HOLE_PX`, `MAX_FILL_ROWS = 12`, `MARQUEE_ASPECT = 1.3`, `ANCHOR_PX` and `GUTTER_PX` are
  internal constants, not settings: each is the mechanism of a law, not a choice a reader can
  perceive. A style still states its own frame widths and its own ground.
- `rhythm.equal_cast` stays a stated code and the search's acceptance test, so the judge's
  contract is still a function plus a reading, not a second composer.
## Alternatives considered
- **Keep the stride and teach it to fill.** Rejected: the band's fixed pair is the hole, and
  closing it means setting a second kind in one region — the checkerboard with better
  arithmetic. A 196 px tile beside a 60 px brief leaves 136 px.
- **Make the four eyes fail instead of state.** Rejected by measurement: folded into the pass
  share they collapsed the corpus, the fullstory day from 13 pages to 11 and its pass share from
  0.40 to 0.25, and bought nothing the composer could print (`evidence/dk0416/`).
- **Fold the crowd floor into the pass share.** Rejected: the pass share is the composer's floor,
  so a floor inside it becomes a cost the greedy search pays with passing spreads (measured:
  `evidence/dk0419/`). The floor decides which page is chosen, not how a page scores.
- **Let the crowd print and charge it.** Rejected: a charge is a price, and a page that can buy
  a spread with four equal cells will. The p11 trade must be impossible, not expensive.
- **Rank the Screening Room by the best picture rather than by rank.** Rejected: the desk's
  product is the rank, and a refused or too-narrow still prints the type marquee instead.
- **Print a video in a brief block, as r9 did.** Rejected by measurement: a video states no
  standfirst, so a 200 px hole opened beside every 306 px still on a Watch page.
- **Stage an exhibit's pictures one by one down a column.** Rejected: it fragments the visual
  field, the defect the plate exists to answer. The group is one mass, judged once.
- **Two feature-well stages, or a stage tint per desk.** Rejected: the stage is the edition's one
  landing place, and a second tint makes the paper a set of cards.
- **Let the composer choose the archetype.** Rejected: the trigger is the day's material, and a
  composer's choice can stage a Screening Room on a day with no ranked video. A named fact is
  auditable; a taste is not.
- **Fill each column to its last line so no page can be called short.** Rejected: density must
  never overwhelm (capture `76ee20bd`). The datum is the foot minus the breathing budget, and the
  mockup's composed air is the reference.
- **Four or more regions on a page.** Rejected: the eye has no path through them, and rule 2 of
  the reader's path says so.
## References
- `docs/curated-edition-design.md` §12.4 (space, the fill ladder, the heft law), §12.9 (the
  reader's path), §15 (the staged grammar, the judges, the round's judge, known limits)
- `backend/tests/test_curated_spine.py` (the datum, the short column, the phone order)
- `backend/tests/test_curated_watch_program.py` (the marquee's rank, the slate's numbering, no
  video in a brief)
- `backend/tests/test_curated_exhibit.py` (the triggers, the keyed rail, the drawn registry)
- `backend/tests/test_curated_perception.py` (the four eyes: the cell hole, the checkerboard, the
  compound mass), `backend/tests/test_curated_rhythm.py` (the stated codes, the crowd floor)
- `harness-local/agent-workflow/evidence/dk0416/` (the dead ends that made the readings state)
- `harness-local/agent-workflow/evidence/dk0419/` (the floor's cost as a pass-share failure)
- `harness-local/agent-workflow/evidence/r10-lane2/census.json` (the exhibit's trigger census)
- `harness-local/agent-workflow/evidence/r10-bar.json` (the bar, measured, with its misses)
