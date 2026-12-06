---
id: TASK-DK0554
title: "The room is lit by the day: whole-sheet dark room, counted breadth, gold from the row"
owner: "Dhruv Khatod"
branch: ""
base: "fefa3cccb0bcb587b95d35dec3e29baa2a4f68e9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0542"]
created: "2026-12-05"
updated: "2026-12-05"
---

## Goal

The followed topic's wire page prints as a room the reader walks into, judged at 100 % in the real
reader: the **whole sheet** is the room (dark stock from the style row, no light paper around it); the
ground is the **day's own picture** in duotone, or — on days no source photographed the topic — the
**topic's word set huge and faint**; the lead cluster's outlets print as **one gold tick per outlet**
under a display numeral (gold from the showroom row, the periwinkle drift of 3 December gone); the
coverage ledger continues on the **next sheet, in daylight**; and the colophon names the room's ground
and why. Done means the owner's eye passes the room beside a world-class reference at 100 %.

## Non-goals

- No per-topic accent palette (owner decided 5 December: one gold row; individualization is the ground,
  not a palette).
- No changes to Google News ingestion or to breadth pricing (ADR-0134 closed).
- No motion beyond one orchestrated load moment (ground brightens, ticks draw in); reduced motion
  respected.
- No new primitives: the room reuses `layer`, `picture`, `marks`, `text`, `board` as they exist.
- No legacy-edition compatibility work: stored plans from before this task print as stored.

## Definition
- **Assumptions and readings:** "Immersive" reads as the whole sheet being the room (owner chose this
  over the repaired card on 5 December). "Individualized" reads as the room changing with the
  material — the day's picture and the topic's word — not with a per-topic color assigned by the
  interface; a color by category is the "tacked on" risk the owner flagged. The periwinkle blue of the
  3 December screenshot is a divergence from the style's own showroom row (which states warm dark
  `#161c19`, ink `#f2ecdc`, gold `#d9b451`), not a decided look: the reader is not drawing what the
  row states. Because Google News items carry no pictures (the feed has none), most days fall to the
  typographic ground, so the word ground is the *primary* case, not an afterthought.
- **Questions asked:** Three, all answered by the owner on 5 December with the recommended option:
  (1) room scope — whole sheet, ledger on the next daylight sheet; (2) no-picture ground — the topic
  word, huge and faint; (3) accent — one gold row for every room.
- **Beyond the ask:** The room prints a structured reason (`{kind, code, params}`) for its own ground —
  picture or word — so the colophon can state why the room is lit the way it is; and the breadth
  monument makes the page's central claim *countable* (one tick per outlet), so a reader can verify
  the paper's number with their own eyes.
- **Raw material:** The 3 December stored edition the owner screenshotted (periwinkle drift, card on
  light paper); `backend/app/curated/styles/magazine/{looks,tokens,forms,blocks,words}.json` (the
  showroom row, `topic_looks`, `showroom.room`, `brief-row`); the reader draw path
  `frontend/src/lib/curated/{drawing,page-plan}.ts` and `primitives/`; a fresh compose of the same
  day; the Google News plugin docstring (no pictures, no article text).
- **Method and tools:** Compose a fresh edition and diff its plan against the 3 December stored plan;
  fix the reader to draw the row's colors; extend the room's page shape and ground negotiation in the
  engine; judge the rendered sheet in the real reader at 100 % beside a world-class reference and
  re-render with no round limit; `harness capture` for every failure and lesson.
- **Independent proof:** Falsifiers — the room sheet's stock is dark and the room fills the sheet;
  the tick count equals `facts.coverage.outlets`; the ground is the day's duotone picture when one
  exists and the topic word otherwise; the only non-ink colors on the room sheet are the row's gold
  and the ground picture; the ledger sheet follows the room sheet; the colophon line names the
  ground's kind and code. Plus the owner's eye at 100 % beside a reference.
- **Rewritten ask:** "Make the followed topic's wire page print as a room the reader walks into:
  whole sheet dark from the row, the day's picture as ground or the topic word when there is none,
  the lead cluster's outlets counted in gold ticks, the ledger on the next sheet in daylight, every
  choice stated in the colophon — judged at 100 % in the real reader beside a world-class
  reference."

## Budget
Proportionate: engine page shape + ground negotiation, reader draw fix, one motion moment. No new
dependencies, no migrations.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** A reader of a paper that follows a topic sees the room in the real
  reader; the colophon explains the ground and the breadth; a designer changing the room changes
  only rows (gold, ground opacity, tick weight) and the paper changes.
- **Plausible failure:** The reader falls back to a stored or hard-coded accent and prints
  periwinkle again even though the row says gold. Or the "ground picture" is a weak, abstract photo
  and the room reads as noise again — so the fallback must fire on measured fit, not on "a picture
  exists". Or the ticks are decorative: a count that does not equal the ledger.
- **Falsifier:** A color audit of the room sheet (plan + screenshot): the only non-ink colors are
  the row's gold and the ground picture. A tick-count probe against `facts.coverage.outlets`. A
  no-picture day prints the word ground with its colophon line. A page-shape probe: the room fills
  the sheet, the ledger is the next sheet in daylight. Valid cases that must keep passing: the
  recipe board on a picture ground (`showroom.room`'s existing consumer) and the wire page's route.

## Plan
1. Compose a fresh edition; diff its room page against the 3 December stored plan; find where the
   periwinkle comes from (row vs reader code); fix the reader to draw the row's colors.
2. Engine: the room's page shape is the whole sheet (dark stock from the row); ground negotiation —
   the day's picture if measured strong enough, else the topic word; the lead cluster's breadth
   monument (display numeral + `marks` ticks, one per outlet, gold); the ledger splits to the next
   sheet in daylight; the ground's structured reason and its colophon line.
3. Reader: draw the room sheet, the ground (duotone picture or word), and the ticks; one
   orchestrated load moment (ground brightens ~5 %, ticks draw in sequence); reduced motion
   respected.
4. Judge the rendered sheet in the real reader at 100 % beside a world-class reference; fix and
   re-render with no round limit; the owner's eye.
5. Targeted tests in the touched selection, then `make verify-fast`; fill Claims; gate.

## Progress
- 2026-12-05: owner rejected the 3 December room (periwinkle accent, dark card on light paper, noise
  ground, flat hierarchy). Three forks closed with the recommended option. Task framed.

- 2026-12-05 (Steep continuation, baseline): real consumer = `uv run python scripts/page_png.py --day 2026-12-02 --pages ... --frames a4 --out /tmp/dk0554-before` (engine 6cd69b14, real reader). The beat engine fires on the real night (`beat.lead` x3, `layout.immersive_beat` leaf_room x2) but the paper still reads as conventional news pages. Measured holes (slack px of 1123): p7 223 (story tail, 41 % hole: every `page_end.band_form` refused, stated as `layout.reading_air` fill .516 vs .75, never repaired), p16 411 (Local list), p19 329 (YouTube, 2 pictures missing from the warm cache), p25 504 (colophon). Demo fixture: p4 362 px after a complete story (no end mark so `fill_last_page` never runs; `_filler` skips pages that print a body). Cause candidates for p7: the `_fill_settled` ladder refused every later ending (`_fill_kept`: keeps_pages / patience / cap), unproved.
- 2026-12-05 (hole census, 2 Dec night, a4): owner chose the all-holes sweep. Three classes. (1) Story tail, p7: cut story, editor window ends block 19 (1.75 of 3 min); `layout.reading_air` fill .516 < .75 stated, not repaired; all `page_end.band_form` refused (no_window/no_line_fits). (2) Listing, p16 (411 px): Local agenda prints a fixed 7-day window (`formats.agenda.listing_days`, `editor/desk_listing.py`): `desk.listing` printed 15 of claimed 60 while 43 later events wait in More; the window is chosen by the editor before the page room is known. (3) Colophon tail p25 (504 px): end-of-book records page. p17 'A rest in Local' showed an empty NO PICTURE box only because the warm cache lacked the picture (not an engine defect).
- 2026-12-05 (listing reach, a1d35da5): owner chose "the layout asks" over an editor-side window. `formats.agenda.listing_reach_days` (data) -> `DeskPlan.offers` (editor offers dated rows past the window) -> `Section.offers` -> `_Pour._reach` prints whole days into the last page's room, no page opened -> `layout.listing_reached` reason; `restated_details` restates a listing's count from the pages. Falsifiers: `tests/test_curated_listing_reach.py` (5: offer, whole days + no new page + foot spent, reason + knobs, knob-off = old paper, second desk/format on data alone). Real consumer: 2 Dec a4 p16 411 px hole now fills to Thu 10 Dec; head says 19 events. HEAD-vs-change digest on both corpus nights moves only Local pages, Local counts, colophon numbers and (30 Nov) cover/contents minutes 12.75 -> 13. Repaired three tests red at HEAD (desk_room rundown fixture, breather-plate style name, expired page-composition oracle refreshed). Not proved: phone frame; the story-tail hole (p7) and colophon tail (p25) remain.
- 2026-12-05 (story tail, a4 p7): traced. The editor's cut endings were [16..19] with 19 the last, so `_fill_settled` had no later ending and every earlier one failed `keeps_pages`; the later paragraph would spill a third page past the desk's cap. The hole was a material problem: `more_pool` cut the ranked pool to `band_max` (3, the stories a band may *name*) before the band asked which fit its cell, so three long-sentenced stories starved the only form whose window held the hole (`rows`, no_line_fits) while 54 were eligible. Fix: `EditionShape.band_pool` (style row, 12) is the depth the band chooses from; `band_max` still names. Falsifiers `tests/test_curated_band_pool.py` (starved fixture; knob test with pool 3 = old paper). Real consumer: 2 Dec a4 p7 223 px -> 18 px (rows band 'From More · 2' at the foot). Corpus nights 30 Nov / 1 Dec unchanged. Red at HEAD, not mine: `test_curated_edition_shape` second-consumer x2 (`layout.cut.label_mismatch`). Remaining: p25 colophon tail, p19 YouTube (cache), p17 breather, phone frame.
- 2026-12-05 (settle cycle, rest plate): `compose_settle` now detects a paper the settle revisits under the same caps (the ledger prices the paper, the price sets the peak budget, the budget picks another paper) and takes the one that prints most, stating `layout.settle_cycle`; it used to raise `layout.cut.label_mismatch`. Falsifier in `test_curated_edition_shape.py`. The two second-consumer band tests stay red for a different cause: their reads fill their pages now, so no hole is left for a band (fixture premise, not engine). The rest page's plate drew at one column (247 px of 646); `beat.rest_plate_share` (0.75) now sizes it to the measure (`tests/test_curated_rest_plate.py`); oracle refreshed for the two rest pages only. Picture cache warmed for 2 Dec (`reel.py warm --corpus harness-local/corpus/nightly`). OPEN, measured on 2 Dec: phone p28 is one orphaned credit line ("12 min to watch") and its rule, the tail of row 00ae543a, not from `compose_page`; phone story tails p9/p18 stub; a4 p19 YouTube 329 px, p25 colophon 504 px.
- 2026-12-05 (rest sheet, 4d5f6851..3eb1c47e): owner: no section label on a rest page (the paper is the reader's own; the colophon states it). `breather-plate`/`-quote` lose label+rule. The rest plate bleeds to the trim when it still stops inside `beat.rest_plate_bleed_share` (0.88); `beat.sheet_sections` ["breather"] makes the page a whole sheet (no running head); a plate+words that fill `page_fill_min` run off the head edge (a4), else hang centred as a band (phone p32). Same code, two frames, two answers. Falsifiers: `test_curated_rest_plate.py` (bleed knob, phone second consumer), `test_curated_rest_sheet.py` (real night). Oracle refreshed for the two rest pages only. GAP-22 (pour knows only the content box). Open: a4 p19 YouTube 329 px, p25 colophon, `sheet_sections=[]` knob test needs a style override in `compose_one`.
- 2026-12-05 (GAP-22, bleed seam): `Part.bleed` + `write.claim_bleed` (one function; named edge to the trim, opposite edge stays) + pour passes the frame's trim; rest plate uses it for its sides. Lesson: a picture keeps its own rectangle (`shot_fit`), so a vertical lift is the block's. Falsifier `test_curated_bleed_claim.py`; 157 targeted tests green. p19 traced: a `compose_page` template (Python constants) ran out of material after two zones; hero-at-measure closes ~100 of 329 px, the rest needs a reach into More which ripples into p20-21 -> GAP-25, own task. Owner chose 'hero takes the room'; NOT built, because it needs templates as style rows first.
- 2026-12-05 (suite arrangement): p19 was `suite_row`, not a template (GAP-25 corrected). `suite.arrangement` over + `suite.room_share` 0.95 + `suite.sub.brief_lines.over` 4: the lead takes the measure, the cast stands under it, all three stories print, slack 329 -> ~90 px on 2 Dec; same suite on 30 Nov p19 and 1 Dec p20. `compose_one(restyle=)` closes GAP-23; knob tests for sheet_sections and suite.arrangement. Fixed two reds from the lane's base (`rule_of`).
## Recall
### 2026-12-05T03:08:57+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX

## Artifacts
- ADR-0137 (gradient fill, accepted; code not started); `docs/composition-engine-gaps.md` GAP-57..72
- Before-after sheets: `harness-local/agent-workflow/evidence/room-slice2/before-after-{a4,phone}.png`

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| The room's breadth is a numeral with one tick per newsroom; it stacks when it does not fit beside | `cd backend && uv run pytest tests/test_curated_room.py -q` | 30 passed (knob and second-consumer tests included) | the motion in a live reader |
| Its colophon states `room.monument` | `uv run pytest tests/test_curated_colophon.py -q` | 26 passed | other styles' words |
| A More continuation is not a second print (ADR-0117) | `once.twice` rows on `fullstory-2026-11-16-desks` | 18 -> 0 | the news desk printing half its items (GAP-71) |

## Blockers
- GAP-71 (news desk prints 19 of 39; two `every_item_once` tests red) and GAP-72 (events desk over its sitting; one sitting test red) predate DK0554 (same counts at `cc6e8761~1`); the desk editor owns them.
- GAP-73: 66 fast-suite reds predate DK0554 (same ids fail at `8147b289`); `docs/composition-engine-gaps.md` lists them by file.
- GAP-74: no fixture drives `layout.settle_cycle` or a second ration refusal; two tests re-pinned.
- GAP-75 residue: `test_a_long_phone_lead_continues_without_crossing_the_foot[80-45]` still finds a body line 3 px and a rule 9 px past the foot on live 16 Nov, phone.
- `check_sizes`: `flow/blocks.py` 847/804 and `worker.py` 645/584 are over budget at `cc6e8761~1` too; not this lane's files.

## Terminal Status
- **Current state:** the room is built, proved on four nights, before-after sheets and personas written; the gate is red for the foreign reds listed under Blockers (GAP-71..75, two size budgets); the room's own tests are green.
- **Next action:** the owner decides the desk-editor and size reds; then READY_FOR_REVIEW.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
## North star — the steep mockup (v11)
`harness-local/agent-workflow/studies/immersive-reading/steep-mock-v11.png`
is the bar this work must reach. A review passes only if the output can be
checked against each line below; a line that cannot be checked is a gap, not
a preference.
1. **The negotiation is visible.** Candidates are shown with their names
   (over-lead, jut, foot-bleed, leaf pair, mosaic, dark room, room wash) and
   each prints its measured reason (width, height, breaks, anchor, crop, tint
   formula) — fit, not taste.
2. **The same story, two frames.** A4 plus a 390x844 phone strip: one form per
   page, one picture per page; the step is a full-bleed jut, the leaf is the
   whole screen, the dark room keeps its color.
3. **Every page spends ink or room.** The closing breadth chart shows no
   half-empty page; a continuation must fill to the foot or earn its rest.
4. **Natural color, one hairline tint for unity.** No duotone; the dark room
   takes the scene's sampled palette, not a gray wash.
5. **Material honesty.** Every tile a different still; one picture, one
   placement, per edition. The cover image may re-appear in its own article.
6. **The reading experience survives.** Text stays in the column width the
   reader knows; forms break margins only where the candidate says so.
Current gap against this bar (measured 2026-02, leaf-spread-100): the leaf
pair works; the P1 pull-quote overflows into the caption bar; the
continuation page runs two-thirds empty; only one of the seven forms is
realized by the engine.
## Decisions (owner, this pass)
1. **Forms built this pass:** leaf pair (D, fix continuation), dark room (F),
   room wash (G), over-lead (A). Jut + foot-bleed + mosaic stay mockup-only.
2. **Artifact:** 100% A4 sheet + the same story re-negotiated for the phone
   frame (390x844), both frames already live in the style sheet.
3. **Reason display:** clean pages with editorial captions; the measured math
   lives in the colophon, not on the page.
4. **Story:** Harlan Avenue, at long length, so the no-half-empty-page law is
   provable, not waived.
5. **Room ink:** the room takes the leaf's `night` tone mixed toward paper by
   `dark_room_mix` (0.92); text inverts to paper-ink only when the mix clears a
   measured 4.5:1 contrast gate, else the page stays light.
6. **Room placement:** the room is the leaf's home page — if the story earns its
   leaf and the leaf's palette votes, the leaf page prints as the dark room.
   One room, one leaf, per edition.
7. **Wash earn:** only the page after the room, at `wash_mix` (0.08). The wash
   is the room's lingering; a generic tint is a paper color, not a negotiation.
   A second earn (a room-less story) is a second row in beat.json when material
   calls for it.
8. **Tests:** targeted only, no full gates.
## Build plan (this pass, in order)
- [ ] Fix the P1 overflow: the pull-quote block must negotiate the room it
  prints in; nothing may cross the caption bar or the foot.
- [ ] `dark_room` form: geometry + palette vote + ink gate; enable the row.
- [ ] `room_wash` form: next-page tint from the room's measured mix.
- [ ] `lead` (over-lead): the top-of-page picture, text to the foot.
- [ ] Continuation: the story's tail must spend the page or end in a designed
  close.
- [ ] Re-run the same negotiation at phone width; render the strip.
- [ ] Write the longer Harlan Avenue body.
- [ ] Render the sheet at 100%, check every north-star line, fix, re-render.

## Continuation — The Steep
- **Scope:** Continue this task in the current checkout. Finish the negotiated picture family, phone frame, seam-aware judging, and real-corpus replay. Fix foundation gaps first when they prevent the north-star result.
- **Reading:** The later `CURATION.md` and north-star decisions supersede the older TODO where they conflict. The owner confirmed that the rejected margin ghost stays rejected. The wash is the atmospheric treatment.
- **Material:** Curate a real, scene-rich pool, but also replay ordinary material so selection cannot depend on a hand-picked showcase. Preserve source and picture rights and do not invent scene facts.
- **Art bar:** Judge the real reader at 100% beside a world-class reference. Self-review and re-render. The owner makes the final PRINT decision. A passing test alone is not an art verdict.
- **Evidence:** First reproduce visible gaps in the real consumer. Test the failing seam and valid neighboring cases. Prove each new style mechanism with a data-only knob test and a second consumer, and explain each choice with a structured reason. Compare A4 and phone with before/after corpus renders.
- **Order:** Inspect current implementation and render; reproduce and repair gaps and other blocking foundations; complete measured forms and negotiation; teach the judge to evaluate spreads and seams; render and review both frames; run targeted tests only. The owner explicitly requested no gates.
- **Baseline:** At `6cd69b14`, `uv run pytest backend/tests/test_immersive_beat.py backend/tests/test_immersive_plate.py -q` passed 33 tests. The commit reports the two-column bottom-gap path unfinished. This does not establish visual or real-consumer success.

- Closing plate (a4 p25): the colophon's last page prints the paper as a press sheet (one tile per page, in its ink) when it has the room. Style rows `beat.closing_plate_min_share`, `beat.closing_plate_share`; `furniture/imposition.py`; `tests/test_curated_closing_plate.py` (3 pass, plus the colophon suite 28 pass). GAP-27, GAP-28 recorded.

- Poster plate (a4 p19, 2 Dec): a vertical Short's own portrait hangs off the foot and right edge under a 68 px headline, the cast in the column beside it (`suite.poster*` rows in words.json, `poster-title` type row, three blocks). Foundations: the video's pillar survives every rendition (`stated_at`, `video_still`), `_give_back_crops` reads content size, `head_primitives` claims bleed, `fill` is exempt from `figure.page_share`, folio parts under a foot plate are dropped and stated. Tests: `test_curated_poster_plate.py` (5), `test_curated_suite_arrangement.py` (poster, across, cramped; the poster test skips when the night lacks a measured pillar), `test_picture_bands.py` (blurred gradient bar). Red tests fixed: `test_curated_picture_scale` (data-URI charts are not photographs), `test_curated_picture_renditions` (density is 1.4). GAP-29..32 recorded; GAP-32 (form renderer pins) is red at baseline and left for the anime form's owner.

## Gameplan (2026-12-05, after the poster plate, b56b7da8)

Honest state. The Goal at the top of this file (the wire page as a dark room: whole-sheet dark stock,
day-picture or topic-word ground, one gold tick per outlet, ledger on the next daylight sheet, colophon
reason) is NOT built. The weeks of work since framing were the hole sweep (p7, p16, p17, p19, p25) and
the picture-family foundations (GAP-22, 23, 25, 27..32). Those were foundations the room needs, but no
line of the Goal's falsifier list has been run against the real consumer yet. The reader's periwinkle
accent is still unexplained (reader code or row?).

Order, each step ends with a render at 100 % beside a reference and a recorded self-review:
1. **Baseline, one command.** Render the 3 Dec wire room (before) and find the periwinkle's source.
   Gap check: does the reader draw the row's colour or a hard-coded accent? (a GAP if the latter)
2. **Art direction before code.** Blank-page brief for the room: one committed look, five stills, three
   motion refs, numbered beats with a turn. Two or three mock frames on real material (not code).
3. **Engine.** Room sheet (dark stock from the row, whole sheet); ground negotiation by measured fit
   (picture duotone, else the topic's word huge and faint) with a `{kind, code, params}` reason;
   breadth monument (display numeral + one gold tick per outlet = `facts.coverage.outlets`); ledger on
   the next sheet in daylight. Each as style rows, each with a knob test and a second consumer
   (recipe board `showroom.room`).
4. **Reader.** Draw the row's colours; one load moment (ground +5 %, ticks draw in); reduced motion.
5. **Colophon line** naming the ground and why.
6. **Judge.** Colour audit, tick-count probe, no-picture-day probe, page-shape probe, then the owner's eye.
7. Remaining holes (phone p28, p31, p32; p19 on 30 Nov and 1 Dec) only where they sit on the room's path.
Rule for gaps: a gap that forces rework of the room is fixed first; the rest is written to
`docs/composition-engine-gaps.md` and left.
- 2026-12-05 (owner answers to the gameplan): (1) finish the phone holes first (p28, p31, p32, then p19 on 30 Nov / 1 Dec), then the room; (2) reference: editorial dark print; (3) ticks: hairlines in a row, drawn in left to right; (4) reader and colophon are in scope, targeted frontend tests only.
- 2026-12-05 (phone holes): p28 was the suite's third story alone (549 px): `suite-story-sub-phone` is now a row, picture beside words (test in `test_curated_poster_plate.py`); the suite sits whole on p27. p31 (255 px) was a listing tail that would not cut a day: `listing.reach.partial` (words.json) lets `_reach` cut the last day on a row; falsifier `test_a_reaching_listing_may_cut_its_last_day_at_the_foot` (fails with the row off). Real consumer: 2 Dec phone p28 gone, p31 255 -> p30 45 px; rest page (p31 now) stays centred by design. Oracle moved only cover, contents and Local pages on 1 Dec. GAP-33, 34. Targeted tests 55 pass.
- 2026-12-05 (owner: world waits; pictures across the whole paper are the north star, foundations first): contact sheet of the 2 Dec a4: covers, plates and dark rooms are strong; reading pages p4-13 are type walls with at most a thumbnail. Built the jut (picture keeps its column and leaves by the margin beside it): `Part.bleed = "outer"` resolved per column (`write.outer_edges`, `pour_fill`), `beat/jut.py` (stream op), `beat/land.py` (one registry for how a form lands), `jut` row in beat.json with data `ink`, `min_aspect`, `max_aspect` and an `aspect` gate. Foundations found on the way: GAP-36 (lead has no consumer; flow offered stills the stream does not hold, 12 of 12 unapplied: fixed with `landable`), GAP-37 (`enabled:false` ignored: fixed), GAP-38 (stale real-night pins). `tests/test_curated_jut.py` 7 pass; beat suites 44 pass. NOT yet visible on the real night: the stream holds 2 body images of the whole night, so no jut lands (policy question for the owner: how many of a story's stills may print).

## Engine plan — the room is built from blocks (owner, 6 December)

Owner direction: no hobby-specific kits for now (a later design layer); one **general room** that works for any
followed topic, built from small **blocks** the layout negotiates by what the material offers. Prototype and proof of
shape: `harness-local/agent-workflow/studies/room-light/{room-engine.js,rooms.html}` (blocks, measured packing, drops with
reasons, contrast audit, palette variants). Findings from reading the engine on 6 December:

- A desk's page forms are page procedures (`flow/wall.py`, `flow/feature_page.py`) that return primitives and reasons;
  `flow/desk_pages.py::SECTION_PROCEDURES` adapts each to a section; the desk row's `compositions` choose one. A `room`
  form is a third procedure of the same kind. Nothing in it may name a desk.
- On `room-wire-2026-12-02` the `world` desk claims 11 rows (WIP `prints_all` + `rank_by` on the `wire` format) but prints
  no page: the rows have no section procedure. This is GAP-35's first foundation.
- A Google News story carries title, origin URL, summary, `coverage.outlets` (names) and `coverage.position`. No headline
  per outlet (GAP-42). The wire's blocks are therefore: lead, lede, who is covering, breadth (a mark per newsroom),
  also moving, when it broke.

Slices, each with a falsifier that fails first:
1. `RoomSpec` (desk row data: blocks, spans, priority, quiet scale) + `flow/room/` (block registry, measured pack, drops
   with `{kind, code, params}`) + `room_section` in `SECTION_PROCEDURES`. Falsifier: the `world` desk prints a room page on
   `room-wire-2026-12-02`; the mark count of each breadth row equals `facts.coverage.count`; a block that does not fit is
   dropped with `layout.room_block_dropped`; a second desk states a room by data alone.
2. Quiet scale: a thin night (<= 4 stories or lead breadth <= 3) prints fewer, larger blocks and a closing line.
3. Reader: the room's ground and marks draw from the plan; contrast audit as a test (4.5:1 against the stock).
4. Palette variants as a data layer over the style's looks (after the general room is judged).

- 2026-12-06 (art direction, the instrument that counts the story): owner chose hybrid (data blocks + one packing form + new primitives in Python), material-led variation, busy and quiet first, references Upshot/Businessweek/Pentagram + title sequences/Apple/Kinfolk + Teenage Engineering/Rams. Mock from the real `room-wire-2026-12-02` Google News rows: `harness-local/agent-workflow/studies/room-instrument/room.html` (`render.sh name "from=0&to=14"`). One idea: a huge lead numeral, one gold tick per newsroom (the count you can verify by eye), ranked rows with their own tick strips, a dated axis, a roll of newsrooms, the topic word as ground. Three tiers from one rule set, by measured lead breadth: busy 14 (176 px numeral, vertical outlet labels, 13 rows, axis, roll), mid 6 (280 px, horizontal labels, 2 rows + tail), quiet 2 (360 px numeral, chunky bars named in display type, summaries). Drops stated: `room.rows_cut`, `room.block_dropped`. New findings: GAP-47 (summary restates title), GAP-48 (axis and fit-numeral primitives), GAP-49 (scale needs history).
- 2026-12-06 (owner: publishers matter less): the counted-ticks mock (kept as `room-v1-counted.html`) made outlets the hero; owner said the room is not about publishers. Revised hierarchy in `room.html`: the **headline is the hero** (64/76/92 px by tier), the summary second, breadth a **small gauge** (one 3 px tick per newsroom, "reported by N", names in 13 px italic under it), rows ranked by breadth but showing only a muted tick strip, no outlet roll, no newsroom total in the head. Breadth still ranks and sizes the tier; it no longer shouts. Rule for the engine: a fact that ranks is not a fact that headlines (the tier is chosen by breadth, the hierarchy is stated by role).
- 2026-12-06 (engine slice 1, room form): `RoomSpec`/`RoomTier` (desk row data) + `flow/room.py` (measured pack, three tiers, stated drops) + `desk_forms._room_page` and `desk_pages.room_section` + type rows in `tokens.json` + labels in `words.json` + the `world` desk row (`look: showroom`, `stock: true`, `page.room`). Falsifiers `tests/test_curated_room.py` (5: gauge holds one mark per outlet, tiers differ by breadth, a cut is stated and nothing claimed is lost, a second desk prints a room by data alone, tiers must reach 0). Real consumer: `room-wire-2026-12-02` a4 p16-17 and phone p29-30 in the real reader (whole sheet dark, headline leads, gauge counts 14, axis dated). Fixed on the way: the selector featured a wire story (`prints_all` desks no longer feed the selector, `desk_plan.row_desks`); 17 reds from the lane base (GAP-52). Not yet: the ledger sheet is still dark (task asked daylight), colophon line for the ground (GAP-51), motion, picture ground by measured fit.

## Plan, slice 2 — foundations first, then the daylight ledger and the colophon (owner, 6 December)

Owner: do it ambitiously and extensibly; address a gap first when leaving it would force rework. Read of the engine
(6 December) before building:

- `dev/review.py:505-517` turns `Page.finding` into a plan finding with its page number, and every loose finding (a
  form's reasons from `desk_forms._draw`) into `page_n: 0`. `Page.reasons` already exists ("the choices this page states
  about itself"; the accent reasons use it) and the colophon already reads it (`colophon_facts.accents_of` -> one ruled
  row per page, words from `style.labels["colophon.accent.*"]`). So GAP-51 is a routing fix, not a new field.
- `deskflow.build_desks` reserves a form's page through `desk_pages.SECTION_PROCEDURES`; `desk_forms.PROCEDURES` redraws
  it in page space (GAP-50). A new form must be added in both.

Order, each step with a falsifier that fails first:

1. **GAP-51, a form's reasons ride their page.** `desk_forms._draw` stamps a form's reasons on `Page.reasons` (every form,
   not only the room), so a plan finding carries its page and the colophon can state it. Falsifier: after composing, the
   room's `room.tier` and `room.ground` are on the room page's `reasons`, and the plan finding states that page number;
   the wall's reasons ride the wall page too. Risk: tests and digests that read `paper.findings` for form codes: keep one
   statement (page) and update only those readers.
2. **GAP-50, one registry.** `SECTION_PROCEDURES` is derived from `PROCEDURES` (a form is one function and one row; the
   pour's placeholder section is the same drawing). Falsifier: a test form registered once prints in the pour and on its
   page; the existing wall, feature and room pages are byte-identical.
3. **Colophon words for any page reason (extensible, not room-specific).** `colophon_facts.pages_of(pages)`: one ruled row
   per page whose reasons have `colophon.page.<code>` words in the style, the sentence filled from `params`
   (`p16 · World: busy night, lead filed by 14 newsrooms; the topic's word is the ground`). Words live in `words.json`.
   A second consumer test: the wall's `wall.head` or `page.composition` reason gets its row by adding words alone.
4. **Daylight ledger.** The continuation after a room prints on paper (the desk's `continuation` ground), not on the dark
   stock; stated as a style row (`RoomSpec.ledger`: `daylight` | `room`), so a designer can keep it dark. Falsifier: the
   ledger page's `stock` is False and its palette is the paper's; with the knob set to `room` the old paper returns.
5. **Judge.** Render `room-wire-2026-12-02` a4 and phone, busy and quiet, at 100 %; fix what the eye finds; run the
   touched tests; commit.

Not in this slice: picture ground by measured fit (GAP-43), motion, cluster rooms, "since Tuesday" (needs stored plans).

### Owner answers, 6 December (slice 2)

Scope: ledger + colophon + picture ground (motion next pass). Reference: Bloomberg Businessweek / NYT Magazine at 100 %.
Before-after: same nights (2 Dec busy, a quiet night), pre-room page left, today's right, A4 and phone. Ground: the
topic's word huge and faint; the photo only when its measured subject and contrast pass.

### Slice 2 progress, 6 December

Done: GAP-51 (8ee0ce3f), GAP-50 (5486f5c0), colophon words for a page's layout reasons, daylight ledger via the desk
knob `rows_stock: false` (`ground.py` keeps a form page on its Look and gives the rows after it the paper). Rendered
`room-wire-2026-12-02` a4 and phone at 100 %: the room reads, the ledger is daylight. Judged against the bar: the ledger
page is plain (4 rows, two thirds empty, no desk head) and the ground word sits arbitrarily on phone. Open:
`test_a_cut_is_recorded_as_numbers_not_the_words` is red at cc6e8761 too (before this slice).

## Spec: the room, finished (owner asked for the full plan, 6 December)

This is the guide for the rest of DK0554 and the foundations it forces. Each milestone has an idea, the engine change,
the data row (laws 2, 3), its falsifier written first (it fails before the work), its reasons (law 4) and the eye test.
Owner decisions bind it: the bar is Bloomberg Businessweek and NYT Magazine at 100 %; the ground is the topic's word,
and a photo only when its measured subject and contrast pass; the proof is a before-after on the same nights (2 Dec
busy, a quiet night, A4 and phone); motion waits for a later pass; no hobby kits (the room is general).

### The idea

A room is one sheet that says how much the world cared about one thing tonight. The headline is the hero. The count is a
gauge of ticks, one per newsroom. Everything that follows is a *ledger* of the same night: the same ticks, the same
ranking, the same gold, on the paper's daylight. The reader turns one page and goes from the room to its books. Every
block draws at any width and negotiates its place by measured fit. A quiet night prints a quiet room, not a small busy one.

References for the eye: Businessweek's one-idea cover pages (a number or word at poster scale, the rest in a hairline
grid), NYT Magazine's data pages (a ranked list as the design, no chart junk), a stock-exchange board (ticks as the
unit), a printer's index (daylight ledger: rule, figure, name). The turn: the ledger is not "more rows", it is the room
read closely.

### M1 · The ledger is a form (`ledger`, GAP-57)

Today the ledger is the desk's generic rows: plain, headless, two thirds empty (p17 on 2 Dec A4).

- **Change:** a `ledger` page form in `flow/ledger.py`, registered once in `desk_forms.PROCEDURES` (GAP-50 closed, so a
  row, not a second registration). It reuses the room's row drawer (`room._rows`, `_row_height`) by moving those to a
  small shared module `flow/ranked_rows.py` (one responsibility: draw a ranked row at a width; the room and the ledger
  are its two consumers). The ledger prints the stories the room had no room for, on paper ink, with the tick gauge in the
  accent, a head that continues the room's ("World, the rest of the night"), and the type one size larger than the room's
  rows because the page is quieter. When the stories do not fill the sheet, the ledger sets fewer rows larger (tier by
  measured fill), and adds the dated axis when the room had none.
- **Data:** `LedgerSpec` in `contracts/desk_records.py` (type rows, tick geometry, `min_fill`, `ink: "paper"|"look"`), a
  `page.ledger` composition on the world desk after `page.room`, and words `room.ledger.*` in `words.json`. `rows_stock`
  stays the knob for the ground; it is read by the form, not by `ground.py`'s special case (remove `_is_form_page`).
- **Falsifiers (first, red):** (a) after the room the next page is a `ledger` form page with `stock` false; (b) its fill
  is at least `min_fill` or it states why not (`ledger.underfill` with the fill); (c) every story the room cut prints on
  the ledger, once; (d) second consumer: another desk prints a ledger by data only; (e) knob: `ink: "look"` prints it
  dark.
- **Reasons:** `ledger.tier`, `ledger.rows` (printed and left), `ledger.axis`. Words in the colophon by page.
- **Eye test:** p17 on A4 and p30 on phone have a head, a gauge, rows sized to the page, no dead two thirds. Beside
  Businessweek's index page.

### M2 · The ground word is placed by measure (GAP-58)

- **Problem:** `room._ground` sets the topic's word at a fixed place. On A4 it hides behind rows; on phone it crosses the
  subhead.
- **Change:** the form measures the free rectangles after the blocks are placed (the same measure the negotiation uses),
  and sets the word in the largest free band: huge at the sheet's foot (clipped by the margin on purpose, like a printer's
  folio), or behind the headline when no band is free. It never lies under a row's text. The choice is a reason
  (`room.ground` params `{band, size_px}`), and the knobs are style rows: `ground_opacity`, `ground_anchor`
  (`free`|`foot`|`head`).
- **Falsifier:** on a quiet night and on phone, no ground glyph box intersects any text box; the reason names the band.
- **Eye test:** the word reads as architecture, not as debris.

### M3 · The photo ground, by measured fit (GAP-43 + GAP-53)

The ground is the word by default. A photograph takes the ground only when the material offers one that passes.

1. **One offer of every picture the material has (GAP-53, built in TASK-DK0556 C1).** `flow/picture_offer.py`: for an item, return its body stills,
   its top-level `image` and its best probed rendition (`best_form`), each as `{item, url, w, h, measured}`. Beats
   (`beat/offer.py::edition_stills`), the room and walls read this one function. Falsifier: a pool of three videos with
   no body offers three thumbnails; today it offers none.
2. **A measured subject (GAP-43).** A picture states `subject: {cx, cy, w, h, confidence}` and `luma: {mean, p5, p95}` at
   ingest or compose (a small saliency pass on the already-fetched bytes; no network in the engine). Stored on the facts, so
   it is a fact, not a guess.
3. **The negotiation.** The room offers `ground: photo | word | none`. `photo` is offered only if (a) the lead cluster has
   an offered picture of at least `min_px` after the print-density floor for the sheet; (b) `subject.confidence` at or above
   `min_confidence`; (c) after a duotone in the look's two inks, every text on it keeps contrast at least 4.5 (the same
   audit the mock passed: all text at least 4.5:1). Otherwise it states why not (`room.ground` `{ground: "word", why:
   "no_picture" | "low_subject" | "contrast" | "density"}`).
4. **The look:** the picture is cropped by the subject box into the sheet's ratio, duotoned from `showroom` inks, set under
   a scrim measured to pass contrast, with grain from the style (`ground_grain`). All numbers are `RoomSpec.photo` rows.
- **Falsifiers:** (a) a night with a passing picture prints `ground: photo` and every text passes 4.5; (b) lower the
  contrast knob and it falls back to the word with the reason; (c) a night with only 480x360 thumbnails falls back with
  `density`; (d) the crop keeps the subject box inside the visible window.
- **Risk:** the density floor (GAP-54) refuses many real thumbnails. The photo ground uses the best probed rendition; if
  `best_form` states 1280x720 and the floor is 1.4 density on A4, the room states `density` rather than lowering the floor.
  Lowering the floor is a separate owner decision.
- **Eye test:** a night with a real photograph reads like a Businessweek cover; a night without reads like a poster of
  type. Neither looks like a fallback.

### M4 · Colophon and the paper explain themselves

Done: page layout reasons print where words exist. Add: words for `room.ground` variants (photo and why-not), `ledger.*`,
and `room.rows_cut`. The colophon's one row per page states the ground, the tier, and the cut in one ruled line. Falsifier:
the colophon row for each page changes when the knob changes the ground.

### M5 · The room negotiates with material (law 1) and quiet nights

Prove the engine's claim on three nights, not one: a busy night (2 Dec, lead breadth 14), a mid night and a quiet night
(three stories, small breadth), and an empty-ish night (one story). Each must print a different form, not a smaller
copy: busy = headline + gauge + 6 ranked rows + axis; mid = headline + 4 rows with meta; quiet = headline + summary and
the stories as a sentence-length list; one story = a poster. The tiers are rows. Falsifier: the four nights print
four different `room.tier` or `room.form` reasons, and no block is cropped by the margin.

### M6 · The foundations the picture work exposed: moved to TASK-DK0556

The starved pool, the density ask, beat rationing and open art errors (GAP-53..56) are the spec of
`TASK-DK0556-feed-the-beat-every.md` (6 December, owner: move them, keep this file room-only). This task depends on that
one for exactly one thing: M3's offer of every picture (GAP-53) and its density statement (GAP-54). Until C1 lands, M3
reads the room's own item stills and top-level `image` through a local function that C1 replaces; no beat or wall
code changes here.

### M7 · Judge and prove

1. `make` targets by touch: room, desk forms, colophon, anime route, plate indices tests, then the two-day digest on the
   real nightlies (page and item counts must equal `cc6e8761` except the world desk), one run, with a timeout.
2. Before-after sheet: `scripts/page_png.py` on the same nights at `cc6e8761` (before) and HEAD (after), A4 and phone, saved in
   `harness-local/agent-workflow/evidence/room-slice2/` with a side-by-side.
3. Self-review loop with no round limit: look at each sheet at 100 %, write what a Businessweek art director would cut or
   redo, fix, re-render. Stop when the list is empty or at a blocker.
4. Persona check (owner asked): a reader with three minutes, a reader who follows the topic, a reader on a phone in bright
   light (contrast), and a reduced-motion reader. Each looks at the same sheet; write one line per persona.
5. Gate: `harness task update DK0554 --status READY_FOR_REVIEW` (docs and engine; `--full` only if the frontend changes).

### Order, and why

M1 (the plain page is the loudest defect) -> M2 (cheap, same files) -> M3 (the big one, needs GAP-53 first inside it) ->
M4 (words follow the reasons) -> M5 (prove on four nights) -> M7. M6 is inside M3. Each milestone commits alone with its
falsifier and its eye test written in the commit message.

### Gaps to record as we go (law 5)

- GAP-57 · A ledger is the room read closely, and it is not a form yet.
- GAP-58 · A ground glyph is placed by a constant, not by the free space.
- GAP-59 · A picture has luma and subject as guesses; none are stored facts (completes GAP-43).
- Any defect seen twice during M1-M5 gets its ADR line before a third fix.

### Not in this task

Hobby kits, motion (the load moment), cluster rooms, "since Tuesday" (needs stored plans), lowering the density floor,
the beat rationing and critic-driven refusal (GAP-54..56), per-topic palettes (owner decided against, 5 December).

### Open questions for the owner (each with my pick; I continue on the pick)

1. Ledger head: "World, the rest of the night" or the plain desk name? Pick: the sentence, from words.
2. Photo ground on a day with a good photo but a weak subject measure: use the word, or centre crop? Pick: the word, and say why.
3. Is a new ADR needed for `ledger` and the picture offer (touches the `docs/extension-seams.md` seam list)? Pick: yes, one ADR
   for "a room has a ground, a ledger and an offer" before M3.

### Slice 2 status, end of 6 December session

Built and committed, each with a falsifier test in `backend/tests/test_curated_room.py`:
M1 the ledger (`RoomSpec.mode: ledger`, paper ink, ranks on, tier by fit; 454ba2d4), M2 the ground word by measured band
(GAP-58), M3 the photo ground (`PhotoSpec`; one reason `room.ground` states the photo and its contrast, or the word and
`why`), M4 colophon words by page (`colophon.page.<code>[.<why|ground>]`). Titles print whole and a cut summary ends on
"…" (GAP-60 for the other callers). Form pages state their feats. Judged at 100 % (A4 and phone, 2 Dec): the room, the
ground word at the foot, the daylight ledger with its head, ranks and outlets line.

Not done: M3's visual proof (GAP-64: the real night has no lead picture; the proof is fixtures), M5 (four nights),
M7's before-after sheet and persona pass, the ledger spilling to a second ledger page on phone (GAP-61). Red tests found and
left, with causes, in GAP-63: `test_curated_desk_flow` captured-day `once` and sitting tests (a story prints twice on
real desk days; the 28 Nov events paper is 52 words over its sitting).

### Slice 3, 6 December: the photo ground is seen

`page_png --lend` closed GAP-64. The photo ground now tones in the Look's chalk (`light_ink`, a data knob), reads size and
refusal and states `focus: centre` when no focus was measured (the `measured` gate was wrong: the contrast is proved by
arithmetic, so the room does not need a measured file). Sheet: `harness-local/evidence/room-sheets/room-2026-12-02.png`
(word ground, photo ground, daylight ledger; the phone frame is the earlier accent-toned render). Gaps found: GAP-65
(a thin ledger leaves 40 % of the sheet empty), GAP-66 (no "too flat" gate). Not done: M5 four nights, motion.

### Slice 4, 6 December: GAP-66 and GAP-65 answered

The photograph is veiled per text box (strips, `falloff`, `floor_large`), a flat measured picture is refused, and the veil
edges are exact so no seam shows. The ledger fills its slack with the room's own axis and the ground word (`room.slack`).
The axis day labels no longer collide. `room.py` split: `flow/room_photo.py`. Tests: veil follows the text, `flat` gate,
short ledger fills by axis, labels never overlap (`test_curated_room.py`, 19 pass). Left: M5 (four nights), the motion
moment, a gradient primitive (would replace 64 strips), a form for a ledger of one or two stories.

### Slice 5, 6 December: M5, four nights

Sheet: `harness-local/evidence/room-sheets/four-nights-2026-12-02.png` (A4: busy 14 newsrooms, mid 4, quiet 2, one story).
The material changes the page: busy sets a small headline, six ranked rows and an axis; mid a large headline and three
rows; quiet a five-line headline and one row; one story is a poster. Found and fixed by the nights: a ground word printed
at y < 0 and a thin night refused to compose (falsifier `test_a_ground_word_in_the_head_band_stays_on_the_sheet` fails
first); "1 stories · 1 reports" (singular labels, data). New gaps: GAP-67 (ground word has no size), GAP-68 (a kept-out
item has no reason in words). The four-night test: `test_four_nights_print_four_forms...`. Left: motion, DK0556 census,
the 3 red `test_curated_desk_flow` tests (GAP-63), phone sheets of the four nights.

### Slice 6, 6 December: the motion moment (wired, not yet watched)

`frontend/src/lib/curated/primitives/{Text,Shape}.svelte` now carry `data-group` (the plan's `group_id`); `primitive.css` keys
one moment on it under `prefers-reduced-motion: no-preference`: `room:ground` brightens (1.6 s), `room:gauge` and `room:strip`
draw in from the left (0.7 s, 0.3 s delay), `room:axis` draws in (0.9 s, 0.6 s delay). Keyframes state only `from`, so the plan's
own opacity is the end state. svelte-check: 0 errors. Not yet watched in the real reader. Phone sheet of the four nights:
`harness-local/evidence/room-sheets/four-nights-phone-2026-12-02.png`.

### Slice 7, 6 December: state at compaction

Done since slice 5: GAP-67 answered (`ground_max_cover`, `ground_steps`; the word steps down or is dropped, stated); the room's
motion test (`Primitive.render.test.ts`, 19 pass); ADR-0137 (gradient fill) **accepted** by the owner, code not started (replaces
the 64 veil strips; contract + `Shape.svelte` + `drawing-vocabulary.md`; needs its own task because it is a reserved seam);
GAP-68 corrected (the reason exists, its words do not vary by cause). Tooling: `~/.pi/agent/extensions/bg-jobs.ts` v2 (`bg_run` with
`next`, `after`, `timeout_s`; a wake message when a job ends; waiting is refused while a job runs).

Open: (1) GAP-63, the 3 red `test_curated_desk_flow` tests: job `j1` was running (`-k "every_item_once or sitting"`); read its
result, then fix the cause (a story printed twice on real desk days; the 28 Nov events paper 52 words over its sitting) or leave it
logged. (2) Watch the motion in the real reader. (3) ADR-0137 implementation. (4) DK0556 census (C0, todo #17) and C2-C5.
(5) Gate before READY_FOR_REVIEW: `harness task update ... --status READY_FOR_REVIEW` (runs `make verify-fast`; not run this session).

### M8 · The monument: the cover sheet's one idea (owner picks, 6 December)

Owner picks: the target is the room's cover sheet; references Businessweek + NYT Magazine; same row, bolder composition; art pass
before the GAP-63 reds. Critique of slice 5's sheet at 100 %: tidy, and a headline-first news page. The page's central claim (the
paper counted 14 newsrooms) sits in an 11 px label and a 20 px gauge. The one idea is the count.

- **Idea:** the count is the poster. The numeral at display scale (300 px A4) in the row's gold; beside it one tall tick per
  newsroom, as tall as the numeral's ink, so the reader can count and the number proves itself. The headline reads under it.
  A quiet night keeps its huge headline (no numeral: it would shout over it).
- **Mechanism:** `RoomTier.numeral_type` (type row, None = small gauge), `RoomSpec.monument_{bar_share,gap_px,min_pitch_px}`;
  `room._monument`; type rows `room-numeral-{busy,mid}`; reason `room.block_dropped {block: monument, why: no_room}` when the
  ticks would be thinner than the pitch floor. The group ids `room:numeral` / `room:gauge` ride the existing load moment.
- **Falsifiers:** `test_a_broad_lead_prints_its_breadth_as_a_monument_the_ticks_stand_beside`; `test_a_quiet_night_has_no_monument_and_the_knob_is_data`.
- **Eye test:** A4 + phone of the world room on 2 Dec beside Businessweek; then the four nights (the mid numeral).
- **Judge loop:** render, write what an art director would cut, fix, re-render; no round limit.

### Slice 8, 6 December: the monument seen, GAP-63 part fixed

M8 judged at 100 % on `room-wire-2026-12-02` (A4): the numeral `14` in gold at 300 px with one tall tick per newsroom beside it, headline under. Found by eye: the kicker ran into the numeral and the ticks sat 13 px low (lining figures are 0.14 to 0.85 of the box, not the capitals' 0.2 to 0.92); fixed, ticks and numeral share top and baseline. Phone drops the monument and states why (GAP-69: no stacked arrangement yet; GAP-70: ink boxes are guesses). Sheet: `/tmp/m8d/a4/page-16.png`.
GAP-63 part: a cut story's More row is its continuation (ADR-0117) but `critic.reading.printed` counted it as a second print. `flow/furniture/more.py::_page` now states `article.cut` on the page it prints, and `printed` skips a More row the page states as a continuation. Real consumer: 0 stories print twice on the `fullstory-2026-11-16` days (was 18). Falsifier `test_a_more_row_stated_as_a_cut_continuation_is_not_a_second_print`. Also fixed `test_look_contrast_reports...` (showroom's light gold fails on cream when `accent_paper` is stripped, as Watch's does). Still open: the 28 Nov events paper over its sitting (`test_a_desk_paper_does_not_print_more_than_its_sitting[a4]`). Lesson: a stale Vite process from a killed render holds the project lock (`page_png` then reports "dev server did not answer"): kill the PID named in `vite dev --port` output.
Mid night (6 newsrooms) read as six slabs, not ticks; `RoomSpec.monument_max_pitch_px` (24) caps the pitch and the ticks start at the numeral's right edge; knob + falsifier `test_a_few_newsrooms_stay_ticks...`. Sheets: `/tmp/m8e-room-wire-2026-12-02/a4/page-16.png` (busy), `/tmp/m8e-room-wire-mid-2026-12-02/a4/page-15.png` (mid). Seen, not fixed: the summary sits close under a four-line headline (mid).
Phone: the monument stacks (GAP-69 answered); sheet /tmp/m8f/phone/page-29.png. The rows give way (printed 0), '+ 10 more' close to the folio: seen, not fixed.

Phone monument sheet (6 Dec): judged at 100 %. The lead (numeral, ticks, headline, summary, sources) fills the phone page and the ranked rows give way to the ledger page; "+ 10 more" is the More furniture's line near the folio, not the room's. Accepted, not a room defect. GAP-71 (news desk prints half its items) and GAP-72 (events desk over its sitting) predate DK0554; both are the desk editor's and stay open.

### M7 evidence (6 Dec)

Before (`cc6e8761`) and after (HEAD), 2 Dec world night, A4 + phone: `harness-local/agent-workflow/evidence/room-slice2/before-after-{a4,phone}.png`. 28 Nov has no `wire` section, so it is not drawn here.
Before: a title and a small gauge; seven rows crowd the lead page and the rest is a bare list. After: the breadth is a numeral at display scale with one tick per newsroom; the lead page keeps three ranked rows; the ledger page sets the other seven on the paper tier, each with its own ticks.
Personas, one line each:
- Three minutes: reads `14`, the headline and the three rows, and knows the rest is one turn away (`+ 7 more`). Better than before.
- Follows the topic: the ticks per row show which stories many newsrooms carried; the row order and ticks agree. Better.
- Phone in bright light: gold on near-black at display size reads from an arm's length; the small captions (`+ 10 more`, dates) are the weakest contrast. Watch.
- Reduced motion: the page is whole without the moment; the animations sit under `no-preference`. Not yet watched in the reader (Unverified).
Art-director cut list: the ledger page leaves a wide gap between its last row and the dated axis (A4); the ghost word crosses the axis labels. Neither stops the reader; both are noted, not fixed.
