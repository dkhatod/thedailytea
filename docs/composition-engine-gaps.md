# Composition engine: the extensibility gaps, verified

| | |
|---|---|
| **Status** | Current (2 December 2026). Each gap was confirmed against the code on this tip and, where a measurement is named, against a real night's plan. |
| **Audience** | The owner, the manager, and any contributor who is about to add a desk, a form or a number. |
| **Source of truth for** | Where the engine is not yet data-driven or not yet correct; the seam each gap should become; what is deliberately not in the engine; the red tests on this tip. |

This file owns the engine's seams. The drawing vocabulary's own unshot moves are a different list
([`drawing-vocabulary.md`](drawing-vocabulary.md) G1–G23b); the pipeline those seams sit in is
[`composition-engine.md`](composition-engine.md).

How to read a row: **Symptom** is what a reader or a lane sees; **Location** is the code that causes
it; **Seam** is what the fix should become (a row, a contract field, a negotiation), not a patch.
A row with no code location was not confirmed and is not here.

## The register

### GAP-01 · Print-once ownership is not landed

**Symptom.** On the real 2 December A4 plan the critic's `once` rule reports **8 rows**: 6 items print
as a feature and again as a row on More; one aggregate row says the editorial plan promised 79 items
that no page prints; one says 27 printed items are not in the editorial plan
(`harness-local/cache/compose/*/day-2026-12-02@9d0c627befb1.json` → `critic.frames.a4.by_rule.once = 8`,
rows in `critic.findings` with codes `once.twice`, `once.missing`, `once.foreign`). The same six
duplicates are on the phone frame.

**Location.** The rule is `backend/app/curated/critic/rules/membership.py:39`. The duplicate is made by
two decisions that never meet: the More set is built from the ids the body printed
(`flow/more_entries.py:105`, `printed_ids` at `:240`) while the accepted "From More" band on a cut
story's last page (`flow/page_end.py:241`) prints a More entry on a body page. The only reservation in
the engine is the cover's still, `flow/book.py:531` (`_cover_claim`); nothing owns an **item** across
pages.

**Seam.** One reservation ledger (a one-placer): an item, once placed, is refused to every later
placer, and the refusal is a `once.*` reason the colophon can print. **That mechanism is not in the
engine on this tip** — no branch of it exists — so the `once` rule is a report, not a law. To reproduce:
compose the night (`make reel ARGS="--days day-2026-12-02@9d0c627befb1"`) and read `critic` in its
bundle.

### GAP-02 · The contents prints the cover's "Also today" cast

**Symptom.** The cover and the contents both print the same cast rows under the same label. A reader
meets every one of those items twice before page 2.

**Location.** `flow/furniture/contents_extras.py:41-51` builds the contents' band from
`cover_cast_rows(...)`, the cover's own cast function; the cover prints the same rows and label at
`flow/furniture/cover.py:210-215`. The two labels are two word rows with one value
(`styles/magazine/words.json:188-189`).

**Seam.** One front owns the cast. The contents' band is either removed (the corrected state a base
that lacks it is already in) or it prints only what the cover did not, and a test holds the two fronts
to it.

### GAP-03 · A story's pictures are hoisted into a plate, and one picture names no item

**Symptom.** On the real 1 December A4 plan, page 6 prints a story's three pictures in one band at the
top of the page (`group_id: exhibit:story`, all at `y_px 227`), not at their authored positions in the
body. A fourth picture on the same page (`group_id: card`, `y_px 665`) names the picture's owner
(`picture_item_id`) but no `item_id`
(`harness-local/cache/compose/*/day-2026-12-01.json`, frame `a4`, page 6).

**Location.** The story plate is deliberate (`flow/exhibit.py:1-25`: a featured story "when at least
three of its own pictures are still undrawn"); suites are staged by `flow/section_exhibits.py:22`. The
owner-less picture is a plan-level inconsistency: `item_id` and `picture_item_id` are separate fields
(`contracts/page_plan.py:232,284`), and a picture may state only the second.

**Seam.** The exhibit should be a **page shape the plan asks for** (a row the section's route names),
so a News read can keep its author's order and refuse the plate; and every picture primitive should
state the item it belongs to, with the picture's own owner as a second field or the same one. The
address half of the invariant is clean: the `src` is one of the owner's stated addresses.

### GAP-04 · Two taste numbers are code constants

**Symptom.** The style system claims every number a designer would tune is a row. Two are not.

- **The contact sheet's row floor.** `ROW_FLOOR_SHARE = 0.62` is a Python constant
  (`flow/sheet.py:34`, used at `:76`) while the same concept is a style row one step away:
  `contracts/desk_records.py:111` `size_floor` defaults to 0.62 and the shipped Watching wall row sets
  `0.4` (`styles/magazine/desks.json:546`). A designer cannot move the row floor without a code change.
- **The reader's frame breakpoint.** `width < 700` chooses `phone`, else `a4`, as a literal in
  `frontend/src/lib/reader/state.svelte.ts:831`. A device that is 699 px wide gets a different paper
  than one 701 px wide, and no row states why.

**Seam.** A `sheet` row in the style (the share, with its reason), and a frame rule the style declares
(`frames[].min_width_px`) so the reader's split is data like every other frame value.

### GAP-05 · A mask that fails to load is silent

**Symptom.** A cut-out plate that does not arrive draws the picture **uncut**, with no reason, and the
shoot's picture count still says "N/N pictures drawn" because a CSS mask is not a picture.

**Location.** `frontend/src/lib/curated/drawing.ts:54-59`: when the resolved reference is null the
style contributes nothing, on purpose ("the picture prints uncut rather than masked by a url nobody
serves"), but nothing records that it happened. `frontend/src/lib/curated/picture-src.ts:41-49`
returns null for an absolute or owner-less reference. The tally counts only `type === "picture"` with
an `http(s)` `src` (`scripts/edition_reel/pictures.mjs:65-80`). The composer's only clip refusal is
**too small**, `clip.mask_too_small` (`flow/draw.py:225-232`); there is no `clip.unavailable` anywhere.

**Seam.** One reason, `clip.unavailable`, stated when a stated mask cannot be drawn (the reader can
detect the failed image load), and a tally that counts a stated mask as a picture that must draw. A
page that lost its cut-out is then a page that says so.

### GAP-06 · The crop law keeps the break-out design-only, and the fill experiment is closed

**Symptom.** A hero crop that would cut a subject is refused, so the manga break-out — a figure that
breaks its frame, recorded as a form whose capability is missing (ADR-0114) — is designed and never
printed. A lower sheet floor (**0.25**) was tried as a candidate and **closed**: it buys fill by
shrinking screens, and the judge did not prefer the page. The shipped Watching wall floor is **0.4**
(`styles/magazine/desks.json:546`). No record of the 0.25 experiment ships in `docs/`.

**Location.** `contracts/picture_crop_rules.py:65`: `keep_share = 0.99`, the measure's own rounding
(`facts.picture_keeps.KEPT_MIN`), so any crop that removes a subject pixel is an amputation and is
refused (`contracts/shots.py:197-210`). The mask/cut-out vocabulary is built
(`contracts/page_draw.py:160-200`, ADR-0122) and delivered (`services/cutouts.py`, ADR-0125), but **no
shipping style block draws a mask or a cut-out clip**: `grep -c 'mask\|cutout'
backend/app/curated/styles/magazine/blocks.json` is 0. [ADR-0114](adr/0114-a-count-band-holds-several-forms.md)
§Consequences already says such forms "stay in the style with unmet needs".

**Seam.** A mask that holds print size (the foundation the break-out needs), then the break-out as a
form row with its needs stated. The 0.25 experiment has **no ADR and no shipped record**; the 0.4 row
is the state of the art on this tip.

### GAP-07 · The feature slot has no duration floor, and the art scores are code

**Symptom.** Nothing in the feature path measures a video's duration. `enough_to_read` returns `True`
for any item that is not an article, so a two-minute short passes the feature gate the same way a
forty-minute video does, and the five item signals never weigh the minutes a video costs.

**Location.** `editor/modes.py:70-80` (`enough_to_read`) measures **reading only**: a video or a track
returns `True` by design, because "a video or a track keeps its notice: its length is watching time".
Combined with `can_feature` (`editor/modes.py:110`), a video shorter than the paper's own preview is
admitted to the feature pool. The art and lead numbers are still code too: `POSTER_MARGIN`,
`PLATE_ASPECT`, `DENSE_SECTION_ITEMS`, `TEXT_RUN_WORDS` at `editor/direction.py:51-65`, and the signal
weights' **prices** are rows (`styles/magazine/bid_terms.json`) while their measurements are code.

**Seam.** A duration signal as a priced row (the bid-term shape already exists), and a per-kind feature
floor as a style row, so "a feature is worth the minutes it costs" is data. The poster margin belongs
in the art rows.

Correction to a common claim: **scoring rows are landed** for the five item signals
(`bid_terms.json`); what is missing is a duration measure and a per-kind floor, not the row mechanism.

### GAP-08 · The colophon prints generated SVG as a picture with no owner

**Symptom.** The colophon draws two generated pictures — the ink strip and the desk chart — as
`picture` primitives whose `src` is a `data:image/svg+xml` string and whose owner is absent. The
invariant test that every picture names the item whose picture it is therefore cannot pass.

**Location.** `flow/furniture/colophon.py:392-405` (the inks strip) and `:431-459` (the desk chart)
build the `Primitive(type="picture", role="ground", src="data:image/svg+xml,…")`.
`backend/tests/test_curated_real_pictures.py:136`
(`test_every_picture_names_the_item_whose_picture_it_is`) asserts an owner for **every** picture on
every real night.

**Seam.** A generated chart is a **shape series** (ADR-0119 amendment 01), not a picture; or the
contract states a third owner kind (`generated`) and the invariant learns it. Either way the test must
be able to pass, because a permanent red is not an invariant.

### GAP-10 · The composition path admits entries, so a board of articles has no page

**Partly resolved.** Item boards now compose before the book builds its contents and More. A
five-item method day prints all five across continuation pages, and the contents names their
actual pages. A second desk and shape use the same board by adding style rows. The original desk
stays in place if the board cannot place every item. Mixed-shape desks fall back to their original
format; the showroom and a real-reader visual review are not proved by this work. The historical
finding below explains why the item path was needed.

**Found 3 December 2026 while proving the board's route end to end.** A `form_routes` row fires
(`plan.art.route` names `procedure.board` on a five-method day), `form_recipes` names the
composition, and `blocks.json` draws the shelf — but the practical desk's page still printed its
format's rows, one lead picture and seven texts, with no band.

The cause is one function. `flow/composition_facts.entries_for` builds a scene's rows from
`item.entries` where `item.shape == route.shape`, so a page shape can only ever be drawn for
material that has **entries** (Anime, and any source that states them). A method has no entries, so
`admitted_composition` refuses and the page falls back to its format.

Two consequences worth stating plainly:

- the board and the showroom are proved at the **renderer** level (the boxes, the exact fill, the
  ground) and not at the **page** level;
- the cell blocks name `{item.*}` slots, which the composition path does not fill (it fills
  `{entry.*}`), so even an entry-shaped board would print empty words today.

**The fix is a seam change, not a row**: a scene's rows must be able to be *items* (title, deck,
picture) for a shape that asks for them, and `values_for` must fill `item.*` beside `entry.*`. That
touches the watching lane's path, so it needs its own brief and its own falsifiers: the anime pages
must print byte-for-byte as they do today, and a five-method day must print a shelf.

### GAP-09 · Known red tests on this tip

**Re-measured 7 December 2026 (TASK-DK0568).** The suite was run on this tip with
`harness-local/corpus` moved aside, which is what a CI runner sees:

```
uv run pytest backend/tests -q -m "not slow" -n 6      # corpus absent
```

`75 failed, 4768 passed` before those two tasks. Measured again on `8003496e`, corpus absent and
nothing else running: `20 failed, 4817 passed, 230 skipped, 4 xfailed`. The More row's title cap
below made the twentieth green (`test_curated_lead_continuation.py` now passes in full: 3 passed),
so **19 remain**. They are the table below;
`[a4]`-style extras appear only when the corpus is present. What the tasks fixed, and why each was a
stale oracle rather than a defect:

**Re-measured 16 December 2026 (nightly `49819398551` on `5cb7626ec`, reproduced at `7d95332c6`,
corpus absent).** `uv run pytest backend/tests -q -m "not slow" -n auto --dist loadfile -p
no:randomly` ran `19 failed, 5080 passed, 228 skipped, 4 xfailed` — five causes, fixed together
(`evidence/worklogs/lanes/nightly-coverage-red.md`): 14 setup errors in
`test_composition_dead_names.py` because `scripts/check_dead_names.py` imported its sibling
`found_nothing` at module scope and could not be loaded by path (`main()` now puts `ROOT` on
`sys.path` and imports `scripts.found_nothing`); two ghost allowlist rows in
`test_reason_coverage.py` (`cover.opening_index`, `cover.opening_index_absent`, deleted by
`a7b8369b4`); a stale `PENDING_WIRING` row in `test_curated_tokens.py` (`longread-standfirst`,
wired by `2ac984288`, now a `WIRED` pin on `cover-opening-text`); the drifted
`frontend/src/lib/curated/fixtures/lead.json` (`41f3e1158` added `kind` and `block_index` to the
plan's text lines; regenerated from `app.curated.dev.skeleton`); and a stale
`test_curated_more_title_handles.py` oracle (`89228556e` made a six-item single-desk paper
More-less, so it now uses `_busy_plan()`'s overflowing day, which prints a More page).

| what moved | why |
|---|---|
| every test that forced `source_desks={"src1": "watching"}` to draw the anime form | the Anime desk holds that form since ADR-0148 (`anime.grid` → `desk_id: anime`), so the fixture must name the desk the route states |
| `test_curated_desk_character` appended its own `anime` row and collided with the shipped one | the fixture's own rule is "a section the style adds can never collide with this fixture": it is `anime.sub` now |
| `test_curated_desk_corpus` listed six seats | the style states eighteen sections (ADR-0134: departments are data), so the oracle names them |
| `test_curated_clean_beacon` lost the YouTube still | `facts.pictures._still_base` kept the payload's path, so a payload naming a placeholder art rebuilt *that* address and the furniture rule refused `placeholder`. The still is rebuilt on the payload's **host** and the **video's own id** |
| twenty corpus-reading nodes across ten files had no skip (`0b9d91e8`, `7d4e0a8f`) | `harness-local/` is untracked, so a runner without it must skip, not red (`private_study.py` states the rule) |
| `test_curated_cap_handoff`, `test_curated_desk_handoff` | the run now reads the reader's desk choices and followed sources; both tests stub those reads |
| `test_curated_tokens`, `test_curated_dev_skeleton` | one unnamed mockup (`settings-v6.html`) and one drifted committed fixture (`lead.json` regenerated) |
| `test_curated_lead_continuation.py::test_oversized_lead_keeps_a_three_picture_plate_usable_and_together` | the plate drew no key register (deleted by `2dc94ab4`), so the oracle asserted a block that no longer existed — and `_register`, the function that drew it, was still in `flow/exhibit.py` with no caller. Deleted; the test now proves what a plate promises: three pictures on one page, numbered in order, inside the frame, each the lead's own |

These are **not** fixed here: they belong to the lanes named below, and each row names the
command or the measurement that shows it.

| node | what it says | the lane it belongs to |
|---|---|---|
| `test_curated_ledger_cost.py::test_a_desks_estimated_printed_minutes_are_its_items_not_its_room`, `test_curated_ledger_fit.py::test_printed_costs_are_the_settled_costs_at_every_fit_step[-1.0, 0.0, 1.0]`, `::test_the_estimate_and_the_settlement_are_distinct_stages`, `test_curated_printed_minutes.py` (all four) | `item.<id>.printed` settles at `0.0` where the fixture's feature prints six paragraphs, so `sitting_words()` returns an empty `Keyed(text='')` and the masthead spells no minutes. One cause: the page prints the story's words as a row's headline and settles no item-owned body words | the editor/flow ledger (ADR-0088 amendment 13). Reproduced with `uv run pytest backend/tests/test_curated_ledger_fit.py -q`, and it already failed at `55d148a3^`, so it predates the departments **Fixed 2026-12-13:** `reading_front` no longer gates full-mode features on having a cut (their bodies pour as reads and settle item-owned words); the named test's fixture now states its one-minutes-desk world (News alone, derived from `open_desks(style)`) per design §14.4. All 19 ledger tests pass. |
| `test_curated_form_renderer.py::test_a_picture_filled_numeral_carries_the_stated_image_and_focal_box`, `::test_one_and_thirteen_shows_draw_different_structures` | the crossing numeral prints with `src=None` and two numerals print where one is expected | pre-existing since `Picture` moved into `contracts/facts.py`: the numeral's source is not carried on the part **Fixed 2026-12-13:** cross/monumental stamps now gate on the hero (desk) page — the cover date line no longer promotes to a fake numeral; fixture states a measured palette so the fill stamps end-to-end; `koma.title` added to `ROLE_BY_TYPE` |
| `test_curated_release_page.py::test_the_numeral_and_its_art_come_from_the_same_band`, `test_curated_numeral_ink.py::test_the_diptych_masthead_is_a_sibling_of_the_plate_row` | the numeral's art and its band are not the same band; the diptych masthead is not the plate row's sibling | the same seam as above: a `form` mark does not carry its picture **Fixed 2026-12-13:** follower bands state `entries` so `requires` passes and they print; masthead pin updated to the current `head`/`group` region structure (rule unchanged) |
| `test_curated_shape_layout.py::test_a_rung_that_states_a_rule_still_earns_that_shape` | the reason is right (`shape.chosen`, `watch.hero2`) but both plates draw at 181 px, so the shape's own structure is not proved by the widths | **Fixed 2026-12-13:** fill-anchored grounds are exempt from the body-picture page-share cap (`picture_part`), so hero2 plates draw at slot width bounded by pixel truth (368×550 / 268×550 in the rung test) |
| `test_curated_exhibit_corpus.py::test_no_staged_page_prints_past_its_frame[phone]` | page 17 of `fullstory-2026-11-16` and of `live-2026-11-16` prints a `card`-group `picture` 12 px past the folio (y 446 + h 350, foot 784). Identical with and without the coda guard, and `[a4]` is clean | the card picture's placement on the phone frame — a separate offer from the page-end coda. Census: `app.curated.dev.review.read_house_bundles()` over both frames |
| the cover rule, on the real day | `day-2026-11-16-desks` at phone width prints the cover's closing rule 19 px past the foot (`y=802, h=1`, foot 784), with the lead's words untouched | the cover's own placement (its closing rule is set from the content, not from the foot). Reader-visible, and independent of the lead's length |

| `test_curated_release_page.py::test_a_stated_source_desk_outranks_the_anilist_shape_claim` | `desk_for` answers `news` with `desk.stated`, so the reader's source move beats the `facts.shape == ranking` claim | the oracle, not the code: ADR-0134 §1.12 retires the source-named rule and §"A topic sits below the reader's own source move and above a bare kind" states the order the code now follows (`2dc94ab4`). The test predates that ADR and needs its ask rewritten: an *unstated* ranking card is claimed by Watching; a stated one lands where the reader put it **Oracle rewritten 2026-12-13** to ADR-0134 precedence above; both halves still asserted in one test |
| `test_curated_edition_blocks.py::test_a_video_lead_prints_on_the_cover_alone`, `test_curated_exhibit.py::test_a_creator_suite_binds_each_picture_to_its_own_headline_with_hierarchy`, `test_curated_worker_failure.py::test_real_oversized_exhibit_fails_job_and_rolls_back` | the cover prints a follower band or loses the lead; and in the suite head a sub cell's headline prints at the `title` role, where the row's own comment says a sub sets it at the body role (`{d-reading-r1, d-reading-r2}` where the oracle expects the lead alone) | the cover and exhibit lanes. **Fixed 2026-12-13 (edition_blocks node only):** not a shared-state leak — the test held no corpus guard, so in a corpus-less checkout `_real_days()` returns `[]` and its bare `next(...)` raises `StopIteration` (the backend gate's stop); it now skips like its siblings when the private corpus or its watching day is absent (assertions unchanged, green with the corpus present). **Fixed 2026-12-13 (exhibit node too):** suite subs now carry their treatment's reader role (`suite_row.stated_title_role`): desktop `band-lead-title` subs draw `body`, phone `cell-title` subs stay `title`, lead alone draws `title` on the wide row. The worker-failure node remains with its lane **Worker-failure node fixed 2026-12-13:** oracle now expects the specific `exhibit_plate_too_tall` refusal (1d5defaa); rollback semantics unchanged |
| `test_curated_compose_plans.py::test_the_fit_law_refuses_the_shape_that_used_to_overhang_the_foot` | no `fit.shape_refused` reaches the plan | recorded 2 December, unchanged |
| `test_curated_dev_review.py::test_house_corpus_readers_get_independent_copies` | fails inside a wider run, passes alone | **Fixed 2026-12-13:** not a loader leak — `build_real_bundles` composes nothing when the ambient corpus dirs are absent, and the test never controlled them. It now patches `CORPUS`/`REFETCHED`/`MEASURED` to a tmp dir (assertion unchanged) |
| `test_curated_shape_layout_corpus.py::test_no_primitive_leaves_the_page_on_the_real_two_show_day` | a `picture` prints above the page (`y_px < 0`, page 12) on `day-2026-12-01` | **Fixed 2026-12-13:** the pour now writes full-width inline-leaf pictures as bands at the content edge instead of pouring a column-width part at a later column's x (`pour_fill`/`pour_section`); day-2026-12-01 probes clean on a4 + phone. (The recorded `y_px < 0` detail was stale; today's failure was x-overflow.) |
| `test_curated_variety.py` (six nodes, corpus present only) | every pinned distance moved: the baselines were measured before the Anime desk held its own page | the variety baselines. They are a measurement of this tip, so they need re-pinning by the lane that changes the pages |

**Also fixed 7 December, in the same lane:** the page end printed a coda 10 px under a story's last
line without asking whether the foot had the room, so on `day-2026-11-16-desks` two phone pages put
the coda's `credit` past the folio (14 px and 5 px). `page_end` now refuses that offer and states
`page_end.coda_refused {item, page, need_px, room_px, cause: foot}`, which is ADR-0121's law: the
material offers, the page decides, and a refusal names its measure.

**Also fixed 7 December, the More row's title cap.** Page 33 of a lead with an 80-word title printed one
back-list row's title 3 px past the foot and its rule 9 px past it. `_take` always took a column's
first unit, so a row taller than the whole column poured and hung past the foot. A row now measures
its title against the style's cap (`more.row.title_max_lines`, 4) and prints the most words that
keep the cap, then an ellipsis; the critic names such a title `fitted.ellipsis` and the colophon
prints **TITLES CUT**, so the row states no second reason for one fact.

The number comes from the material, not from taste. Every title in 30 captured days rendered through
`more-row` at the phone measure (346 px, 16.5/21 px): **10,177 titles** — 3,483 take one line, 5,223
two, 1,461 three, **10 four, none five**. A cap of 2 would shorten 1,471 rows (14.5 %, one row in
seven); a cap of 3 would shorten the ten; a cap of 4 shortens no captured row and still stops
the 27-line title no paper sets as a list line.

One invariant `_take` still breaks, and this lane does not fix it: **a unit taller than its own
column should travel to the next page, never pour past the foot.** No captured day has one now that a
title takes at most four lines, so the next real case must prove the rule before it is built.

**Re-measured 3 December 2026.** Two of the five below were stale and are fixed: the exhibit tests
asserted three cells where `suite_row._cells` deliberately prints two, and the picture-move tests
stated no palette and no subject coverage, so the row they were testing could never fire on their
fixture. One more was found and is **not** a stale assertion but a shared-state leak:

| node | what happens | why it is not a product defect |
|---|---|---|
| `test_curated_form_renderer.py::test_a_picture_filled_numeral_carries_the_stated_image_and_focal_box` | the crossing numeral prints with `src=None`, so it draws no cover | pre-existing since the facts refactor moved `Picture` into `contracts/facts.py`: the numeral's source is not carried on the part. Not caused by the board or the showroom, which do not touch `form` marks |
| `test_curated_form_renderer.py::test_one_and_thirteen_shows_draw_different_structures` | two numerals print where one is expected, same root cause | as above |
| `test_curated_boxes_corpus.py::test_a_real_day_draws_nothing_past_the_paper` | fails inside a full `pytest tests` run, passes alone (`uv run pytest tests/test_curated_boxes.py -q`: 2 passed) | a module-level loader is mutated by an earlier test file; the composed day is the same day in both runs. Find the leak before trusting any cross-file count |

The five recorded on 2 December:

Read them; do not fix them in a lane that does not own them. Each was run on this tip
(`uv run pytest <node> -q`, 2 December 2026):

| Node id | What it says when it fails | Why it is expected |
|---|---|---|
| `backend/tests/test_curated_compose_plans.py::test_the_fit_law_refuses_the_shape_that_used_to_overhang_the_foot` | `assert refused` is empty on both frames: no `fit.shape_refused` reaches the plan | The test asks for the refusal's record. Whether the diptych now fits, or the fallback stops stating why, is **not proved** by this lane |
| `backend/tests/test_curated_release_page_land.py::test_a_counted_minute_never_prints_as_an_anime_runtime` | `assert '29 min' in []`: the continuation returns no lines for the plan | It asks that a stated 29-minute runtime prints; the plan it builds returns no lines. Why is **not proved** here |
| `backend/tests/test_curated_pairing_reading_page.py::test_a_reading_page_prints_no_other_story` | A reading page carries another story's words | Consistent with the accepted "From More" band landing on a reading page (GAP-01); the ruling that accepts it is not in `docs/` |
| `backend/tests/test_curated_pairing_reading_page.py::test_more_does_not_repeat_an_item_an_earlier_page_printed` | `More repeats a printed item` on `live-2026-11-16` and `day-2026-11-30`, both frames | Same: the band is accepted, the assertion predates it |
| `backend/tests/test_curated_page_compositions.py::test_only_the_composed_desk_s_pages_move` | 41 pages of two refetched nights moved: cover, contents and other desks, not only the composed desk | The oracle is a byte baseline; it needs the accepted changes re-baselined, or the isolation it names is broken |

### GAP-10 · A day resolves differently in the two scripts

**Symptom.** A bare date and a full stem are not interchangeable. `page_png.py` resolves a bare date to
exactly one file (`real`, `refetched`, `measured`, `nightly`, in that order, then a substring match);
`reel.py` reads only `day-*.json` stems and needs the full stem, hash included
(`day-2026-12-02@9d0c627befb1`).

**Location.** `scripts/page_png.py:53,77-101`; `scripts/edition_reel/reel.py:60-79`.

**Seam.** One resolver in `scripts/edition_reel/compose_days.py`, used by both, that returns the
resolved day **and** the way it was named. Doctrine and the command examples are in
[`composition-engine-operating.md`](composition-engine-operating.md#corpus-day-resolution-the-trap).

## Closed or narrowed by ADR-0134 (landed 3 December 2026)

| gap | what changed | what remains |
|---|---|---|
| A style row named a **source** to route an item (`desk_rules` by `source_name`, `subject_claim` by outlet) | the World desk now claims `facts.topics has world`, so its items are claimed by material and not by a brand | `desk_rules` still holds two `AniList` rows and three desks still carry creator `subject_claim` rows: the retirement is in progress, and each shipped row has a stated replacement that keeps the paper identical |
| A new source's fact was an engine change | `facts.topics` and `facts.coverage` are typed, defaulted fields, and `FACT_PATHS` derives from `ItemFacts.model_fields`, so a claim, a rung or a section record may name them on the next load with **no code** | — |
| A substring test stood in for membership (`in`) | `has` is exact membership in a stated list; `in` keeps its meaning, so no existing row moved | — |
| A count of newsrooms had nowhere to live | `facts.coverage.count` is a derived path, so breadth is a `gte` on an integer like any other comparison | one source states coverage today; the second consumer decides whether the offer shape moves to `contracts/offers.py` (ADR-0121 §5) |
| A board's numbers were a module's | `forms.json` `board` states the columns, gutter, wide-aspect, balance, narrow share, smallest cell and preference; the packer reads the row | the **route** that prints a board is not wired yet: `flow/board.py` packs, and no desk names it in `form_routes` |
| `desk.shape` and `desk.topic` were ADR-0100's ladder steps with no code | both are claim codes, and both print their own reason | — |

**Two reds this work did not touch, and one it found:** `test_the_committed_css_is_exactly_what_the_sheet_exports`
fails on this tip because `tokens.json` gained `--type-band-lead-title` and the committed
`tokens.generated.css` was not re-exported; and the five Ruff findings in `make verify-fast` are
still there. Neither is caused by ADR-0134's work, and both are named rather than waved through.

### GAP-11 · A still has no content hash; identity is inferred from its measures — **resolved 5 Dec**

`PictureFacts.content_hash` is the sha256 of the source bytes, measured at ingest (`picture_quality.measure`) and mapped by `facts_payload`. The beat pool keys on the digest where ingest stated one; the fingerprint is the fallback for facts measured before the digest landed. Additive optional field, no schema bump.

The steep's uniqueness law (one source still = at most one placement per rendition) needs
the **content** identity of a still. `Picture` carries an address and the measured
`PictureFacts`; ingest decodes the file's bytes to measure them and stores no content
hash. The beat pool (`flow/beat/pool.py`) therefore dedupes on the normalised address
plus the measured fingerprint (`px_w`, `px_h`, the palette's ink) — a proxy: two
byte-identical files under two names dedupe, because ingest measures the bytes and the
fingerprint follows the bytes, but the exact key is absent, and two distinct files of
the same size and ink colour would collide.

**Evidence.** The steep's mock shipped one file under two names
(`mo-songs-2.jpg` and `plate-hero-20min-songs.jpg`, one md5) and a filename-based check
missed it; the fingerprint check catches it.

**Fix when the lane lands it.** Ingest computes a content hash at measurement time —
it already decodes the bytes, so the hash costs nothing — and stores it on the picture
record; the pool dedupes on the hash. Until then the fingerprint is the key, and its
collision mode is stated here, not discovered.

### GAP-12 · The price has no salience authority — **resolved 5 Dec**

The flow reads the plan's reading order: the lead prices at full salience, every later story decays by its position. The flow never imports the editor and never restates the rank.

The steep's price is `salience × scene × novelty − room − ink`. The scene is measured
(`PictureFacts`), novelty and room come from the pool and the frame — but **salience has
no home**: the ranker selects items, it does not state a per-story salience the flow can
read. Until an authority is stated, every form that prices a still must invent its own
number, which is the two-authorities antipattern the facts layer exists to remove.
`flow/beat/negotiate.py` therefore takes salience as a parameter and says so in its
signature: the caller owns the number. The fix is the ranker or the plan stating
per-item salience, and the negotiation reading it.

### GAP-13 · Scene quality has no measured predicate

A scene's placeability in [0, 1] — its quiet region, its subject's safety — is measured
from `PictureFacts` (quiet regions, subject box, palette) but the composite is computed
in `flow/beat/gates.py`, not stated where the house pattern puts it: `picture_facts.py`
says the measured predicates live with the types they judge. One consumer (the beat
gate) computes it; the dark room's tint chooser will be the second. Until then it stays
in the flow, stated in the module docstring; the second consumer is the moment to lift
it to the facts layer, not before.

### GAP-14 · The test fixtures have no scene stand-in

`drawn_picture` (`tests/curated_editor_fixtures.py`) states a measured still with no
palette, no quiet region and no subject. Scene-dependent tests — the beat gates, the
dark room's tint, the mosaic's floor — must hand-build a `PicturePalette` (night,
accent, ink, chroma, clusters) of about fifteen lines each. A `scene_picture(...)`
helper beside `drawn_picture` would make each a two-line fixture. Development-time
friction, not a product defect; it does not change what the engine prints.

### GAP-15 · A figure that flips its own paper had no settle — **resolved 5 Dec (DK0554)**

**Symptom.** The essays second-consumer fixture raised `layout.cut.label_mismatch`: the ledger prices the
paper, the price sets the sitting, the sitting sets the peak budget, and the budget chose a paper with a
different read, so no fixed point existed. **Location.** `flow/compose_settle.py`, the settle loop (it only
compared a paper with the one before it). **Seam.** A paper revisited under the same caps is a cycle: the
paper that prints most of what the editor offered wins and the paper states `layout.settle_cycle`.
Falsifier: `test_a_figure_that_flips_its_own_paper_settles_on_the_richer_paper_and_says_so`.

### GAP-16 · A band's offer depth was its naming count — **resolved 5 Dec (DK0554)**

**Symptom.** 2 Dec a4 p7 ended 223 px short: the only band form whose window held the hole was refused
`no_line_fits` while 54 stories were eligible. **Location.** `flow/page_end.py` cut the ranked pool to
`band_max` before the band measured which stories fit its cell. **Seam.** `band_pool` (style row, 12) is the
depth the band chooses from; `band_max` still names. Falsifiers: `tests/test_curated_band_pool.py`.

### GAP-17 · A rest page's plate was sized by a column, not negotiated — **resolved 5 Dec (DK0554)**

**Symptom.** 2 Dec a4 p17: a 247 px plate on a 646 px measure, 480 px empty. **Location.**
`flow/furniture/breather.py` passed `state.column_width`. **Seam.** `beat.rest_plate_share` (style row)
sizes the plate to the measure and the share of page height; `plate_width` is the one rule, both frames.

### GAP-18 · The fixtures cannot make a hole on demand

**Symptom.** The two second-consumer band tests (`test_curated_edition_shape.py`) are red: reads now fill
their pages, so no band window opens, and `facts(minutes=, words=)` does not change how much body prints.
**Seam.** A fixture builder that states the hole it wants (`hole_share=0.3`) by sizing the last paragraph
from the measured page, so a band, a coda or a foot form is proved on a stated hole, not a lucky one.

### GAP-19 · A cold picture cache read as a finished render — **resolved 5 Dec (DK0554)**

**Symptom.** Every earlier 2 Dec review judged "NO PICTURE" frames. `page_png` already exited 1 for a
broken frame, but the line was lost in the progress output and named no fix. **Seam.** It now prints the
exact `reel.py warm --corpus … --days …` command when a still is missing.

### GAP-20 · An oversized head was cut through its rows — **resolved 5 Dec (DK0554)**

**Symptom.** 2 Dec phone p28 printed one credit line ("12 min to watch") and its rule, the tail of a
BBC row. **Location.** `flow/head_split.py` cut the News suite's head at a text line and only knew the
`exhibit:story` plate as atomic. **Seam.** Parts sharing a `group_id` are one item; a cut never falls
inside an item that fits a page (`_item_spans`). Falsifier: `tests/test_curated_head_split.py`. Red at HEAD, not
this change: `test_curated_lead_continuation[80-45]` (a body line and rule on p24).

### GAP-21 · Two bands could print the same story; the ration ignored the frame — **resolved 5 Dec (DK0554)**

**Symptom.** 2 Dec a4 p7 and p13 printed the same "From More" pair (a print-once breach, GAP-01's family),
and the phone left 0.67 and 0.79 holes to `edition_rationed` because 2 bands per edition is a density of the
25-page A4, not of the 45-page phone. **Location.** `flow/page_end.py` chose every hole's band from the same
pool before any was taken. **Seam.** The later hole chooses again from what the earlier left
(`band_for(..., avoid=taken)`), and `EditionShape.band_ration` states the ration at the print frame's
density. Falsifiers: `tests/test_curated_band_pool.py`.

### GAP-22 · The pour knew only the content box; a bleed was a post-measure hack — **resolved 5 Dec (DK0554)**

**Symptom.** The mock's foot-bleed, jut and step break the margin; every measure assumed x in
[0, content_px], so the rest plate swapped its picture part to a negative `x_px`. **Seam.**
`Part.bleed` (`head|foot|left|right`) is a claim on trim edges; `write.claim_bleed` is the one function
that turns it into a box (the named edge moves to the trim, the opposite edge stays); the pour passes
the frame's trim. No claim is the box as measured. **Lesson.** A picture keeps its own rectangle
(`shot_fit`), so a taller box only letterboxes it: the sides can be claimed, but a vertical lift of a picture
is the block's (`breather.bled`). Falsifiers: `tests/test_curated_bleed_claim.py` (every edge, a second
consumer, the phone's trim), `tests/test_curated_rest_plate.py`, `tests/test_curated_rest_sheet.py`.
`beat.sheet_sections` names the pages that are whole sheets. Parameter test for `sheet_sections = []` still owed
(GAP-23: `compose_one` takes no style override).

### GAP-24 · A bleed has no mark the reader can read — **open**

`Primitive.form.bleed` exists only inside `FormMarks`, which needs a route and a form id, so a flow-made bleed
cannot drop the picture's one-pixel hairline at the trim. **Seam wanted:** a `Primitive.bleed` edge list on the
plan (OpenAPI regenerated) that the reader reads to drop the hairline on the claimed edges.

### GAP-25 · A suite stood in one arrangement whatever room its page had — **resolved 5 Dec (DK0554)**

**Symptom.** 2 Dec a4 p19 (Veritasium suite): the lead beside one sub cell, the third story shed, 329 px of
page empty. **Misdiagnosis recorded.** I first blamed `flow/templates.py` (Python constants): wrong for this page,
which is `flow/suite_row.py`, already style data (`suite.lead.share`). Templates stay code (still a gap for
other desks) but did not cause this hole. **Seam.** `suite.arrangement` (`across|over`) and `suite.room_share`
(words.json): the row offers the lead over its cast first and keeps it only when it fits the share of the body
the frame allows, else it stays across; `suite_printed_ids` asks the plate itself, so the spare set and the page
cannot disagree. Falsifiers: `tests/test_curated_suite_arrangement.py` (real night, parameter = old paper, cramped
share falls back). Open polish: a sub cell's picture is capped at 212 px (`suite-story-sub`) in a 323 px cell.

### GAP-23 · `compose_one` could not take a style change — **resolved 5 Dec (DK0554)**

`compose_one(..., restyle=fn)` changes the loaded style before composing, uncached. Parameter tests now exist for
`beat.sheet_sections` and `suite.arrangement`.

### GAP-26 · The critic's rows are not named by their rule — **resolved 5 Dec (DK0554)**

`number_unkeyed`, `number_zero`, `count_disagrees`, `minute_wordless` come from the rule registered as
`number_disagrees`, so a caller that took a code's first word got a name no rule has (two fixture-edition tests
were red at the lane's base for it). `critic.rules.rule_of(code)` maps a row to its rule; `ledger.CODES` is the
one list. Unresolved and noted: those fixture editions carry no item minute keys, so the cover and contents print
unkeyed minutes. The critic is right; the fixture predates the ledger.

### GAP-27 · The colophon's pour orphans one source row — **closed**

On 2 Dec a4 p25 the sources list ends with one row ("Vox · 1 item") at the head of the second column, under no head. The balanced pour in `furniture/colophon.py::_pour` keeps a head with two rows but not a list's tail row; a guard for it did not fire, so a second path (the page fallback) splits the list. Foundation to build: one "a list never turns a column on its last row" rule that every pour path shares.

GAP-27 closed: the note under a list is its own group (`colophon:<section>:note`), and `_never_one_row_over` ends every pour path, so a list never turns a column on its last row.

### GAP-28 · The colophon has no style part of its own — **open**

The closing plate's parameters (`beat.closing_plate_*`) live in `beat.json` because the colophon has no fragment, and its air constants (`INK_BAR_PX`, `COLOPHON_FOOT_AIR_PX`) are still Python. A `colophon.json` part would hold them all.

### GAP-29 · The pour's tuning numbers are not style rows — **open (DK0555)**

**Symptom.** Two numeric parameters ride the `labels` string channel: `pour.fill_floor`
and `pour.max_trailing_slack_px` are read with `style.labels.get("...", "220")` — a missing
key or a typo falls back to a number nobody stated, and neither parameter is declared anywhere a
reader finds it. The same family sits in code: `head_height + 96 > self.bottom` in `_place`
(load-bearing for page breaks, no comment), `spacing_px[1] * 6` in `_stands_hollow`,
`FILLER_MAX_ROWS = 12`, `FILLER_MIN_ROOM_PX = 60` and `PAGES_ALLOWANCE = 20` in
`pour_state.py`. **Location.** `flow/pour_section.py` (the reads), `flow/pour_state.py`
(constants). **Seam wanted.** One typed row on the style contract (a `PourRules` field, loaded
and validated like `Fit` or `Tokens`) holding the floor, the max trailing slack, the filler
cap and min room; the 96 px first-lines heuristic named and its measurement stated. Law 2:
a number a designer would tune is a row, not a string or a constant.

### GAP-30 · Dead plumbing in the pour — **open (DK0555)**

**Symptom.** Three vestiges of earlier ladder designs: `_Pour.cuts` is stored in the
constructor and read nowhere; `_Pour._columns_at` is defined and called nowhere; `_fill` takes
`moves: list[str]`, the caller allocates the list and the callee ignores it. **Location.**
`flow/pour.py` (`cuts`), `flow/pour_fill.py` (`_columns_at`, `moves`). **Seam wanted.**
Remove once the surrounding placement is proved stable by the pour test suite; the page
ladder's five moves now state themselves through the style's `fit.moves`, so no caller
needs the vestige.

### GAP-31 · The block metrics cluster is private: one measurement is held by its privacy, not by a name — **open (DK0555)**

**Symptom.** Composition obeys RULE-006 (the same fonts and metrics in composition and
rendering) only because the metrics helpers — `_text`, `_rows`, `_initial_font_px`,
`_reserve_initial`, `_half_up`, `_up` — are private to `flow/blocks.py`. A copy-paste into the
critic or the renderer would compile and drift silently. **Location.**
`backend/app/curated/flow/block_text.py`. **Seam wanted.** One named metrics module that
composition and critic import, so a second copy becomes a review event instead of a silent
drift.

### GAP-32 · The type checker does not see across the pour's lanes — **open (DK0555)**

**Symptom.** After the split of the pour into its page, section and fill lanes, pyrefly
type-checks each lane against its own class and rejects the self-type annotation (self must be
a subclass of the defining class); cross-lane calls (`_filler` → `_group_head`, `_place` →
`_roll_back`) were uncheckable until the lanes' cross contract was declared on the shared state
(`pour_state._PourState` stubs, `raise NotImplementedError`). **Location.**
`flow/pour_state.py`, `flow/pour_page.py`, `flow/pour_section.py`, `flow/pour_fill.py`.
**Seam wanted.** Nothing to fix in the engine: a contributor splitting `book.py` or
`compose_settle.py` the same way must budget for the stub contract, and knows the test suite
is the cross-lane oracle, pyrefly the within-lane one.

### GAP-33 · The pour and the More desk balance columns with two private copies of one mechanism — **open (DK0555)**

**Symptom.** The page's column engine (`pour_fill._PourColumns`: the per-column heights, the
balanced take, the "never turn a column on its last row" guard) and the More desk's layout
(`furniture/more.py`: `_column_height`, `_balanced`, `_take`, `_with_its_row`,
`_never_one_row_over`) implement the same column-balancing rule twice, each with its own
constants. A fix to one balancing rule (like the owner's list-tail rule of GAP-27) can drift
from the other. **Location.** `flow/pour_fill.py`, `flow/furniture/more.py`. **Seam wanted.**
One named column module both import: heights, the take, the tail guard — so the rule "a
column never turns on its last row" stands in one place.

### GAP-34 · `book._compose_at` is a 300-line pipeline whose middle stages have no names — **open (DK0555)**

**Symptom.** The book's page kit (the running head/folio, the opener picture) now stands in its
furniture homes, but the middle of `_compose_at` — settle, cover claim, build, plate offer,
beat offer, pour, wash, recipe, render, compositions, more, ending, furnish, ground, findings,
and the colophon's one-time append — runs as one unbroken function of sixteen parameters, with
its state in locals. A new stage (a desk, a mark, a negotiation) joins by inserting a block, and the
order of stages is visible only by reading. **Location.** `flow/book.py` (`_compose_at`).
**Seam wanted.** Named stage functions over one small pipeline state, in a list whose order
is the paper's order: the pipeline that reads like the paper it builds.

## Deliberately not in the engine yet

These are not defects found by accident; they are the state the owner and the lanes already stated.
Do not read a document that omits them as claiming they exist.

- **A reservation ledger / one-placer.** Not in the engine (GAP-01). It reserves one picture address
  (the cover's still) and no item.
- **An item scoring model.** The five signals score a cut with prices as rows; a model that replaces
  the rule is design only (`editor/__init__.py:1-10`, design §7.3).
- **The body picture-set redesign.** A featured story's pictures still become one plate (GAP-03).
- **A mask that holds print size.** The break-out waits for it (GAP-06).
- **Debloat of `backend/app/composition/`.** The old pipeline still has live callers for legacy
  editions. It is not dead; [`composition.md`](composition.md) covers it and is marked partly expired.

## What this file cannot tell you

- The record for the sheet-floor experiment (0.25 closed, 0.4 shipping, GAP-06) is **not in
  `docs/adr/`**. If that decision must bind future work, it needs an ADR; this file does not invent one.
- The `once` counts are a snapshot of one real night. They will move as the lanes land; re-read
  `critic.frames.a4.by_rule.once` rather than quoting this file's number later.
- The known-red list is the set this lane measured. A full-suite inventory lives in the integration
  health run, not here.


### GAP-35 · A video's pillar was lost between the measure and the page — **closed**

A Short is a 9:16 portrait inside a 16:9 file, and ingest measures that (`picture_frame`), but three places dropped it: the rebuilt 16:9 still (`video_still`) kept no frame, `stated_at` overwrote the frame with the form's letterbox, and `_give_back_crops` read the file's pixels instead of its content. So no layout could ask for the portrait the material offered. The video's pillar now survives every form (a 4:3 form holds it at full height over 42 % of its width), and a flat-enough blurred bar (std up to 20) is a bar. **Still open:** the nightly stores measured frames from before the threshold moved, so an old night needs a re-measure (`scripts/corpus_measure.py` stops at its 200-request ceiling on a whole night; a one-source re-measure would do).

### GAP-36 · A head does not know where it starts — **open**

`suite_head` is laid out at `top_px = 0`, but the pour sets it under the desk's own head (107 px on p19). The poster plate bottom-anchors on `room`, which is only true because the desk head and the page margin happen to agree. A head needs the page's real top (and a foot-bleed needs to know the trim), as an argument, not a coincidence.

### GAP-37 · Folio clearing is a post-pass — **open**

A plate that bleeds off the foot hides the folio's section word, and `clear_folios_under_plates` removes it after the fact. The folio should be laid out knowing the page's bleeds, as the rest sheet's running head is.

### GAP-38 · Stale pins in `test_curated_form_renderer` — **open**

Two tests are red at the baseline (not caused by this task): the phone's anime poster no longer fills its numeral from `entry.picture`, and a thirteen-show day prints 2 titles where the test expects 13. Either the engine changed on purpose and the pins are stale, or the form regressed. It needs the anime form's owner.

### GAP-33 · A block's picture size is pixels, not a share of its cell — **open**

`suite-story-sub-phone` capped its picture at 120 px, so the phone's third story printed a 119×67 thumbnail and spilled alone onto a page (549 px of foot). The fix was a different block (a row), which is data, but every cell block states its picture in px. A picture that asks for a share of the cell it sits in would have made the cap follow the frame, and the same block would serve a4 and phone.

### GAP-34 · A reaching listing cut only at whole days — **closed**

`_level` returns nothing unless a day fits whole, so a listing's last day left a hole the size of that day (phone p31: 255 px). `listing.reach.partial` lets the pour cut the last day at the foot, on a row, with its head. The cut is a style row; parameter test in `test_curated_listing_reach.py`.

### GAP-35 · A followed topic has no route, and a headline-only wire story cannot survive the cut — **open**

Measured 5 December on a fixture night (`harness-local/corpus/real/room-wire-2026-12-02.json`: 14 Google-News-shaped stories, `topics: ["world"]`, 1–14 outlets each, no pictures, one-paragraph body). `desk_for` claims all 14 for the `world` desk (`desk.topic`), yet `plan.desks` gives `world` zero items and the `news` desk none of them: they are cut before any page (one printed, in More). `showroom.room` has no consumer (`grep showroom desks.json` is empty) and `look_for_topic` has no caller outside tests. So the room named in ADR-0134 §1.6 cannot print on any night. Two foundations are missing before the room can be judged: (1) a route that gives a followed topic's items their own pages (the desk's `stock`/`look` flags already make a dark sheet for `watching`), and (2) a way for breadth to carry a headline-only story past the cut.

### GAP-36 · The beat engine decides what the page rarely receives — **partly closed**

Measured on the 2 Dec night. (1) `beat.lead` is a stated reason with no consumer (`grep "beat.lead" backend/app` finds only the frame parameter), so the over-lead changes nothing on the page. (2) The pool offered every still a story states (`06f24d` alone states 29) and the stream holds two image blocks of the whole night; all 12 flow decisions came back `outcome: unapplied`, because the form chose a still the stream does not hold. **Closed:** a flow slot now asks only about `landable` stills (`held_images` → `negotiate_beat(landable=)`), and a form's landing is one registry (`flow/beat/land.py`). **Open:** the lead has no landing; and the paper holds so few body pictures that a form has little to land on. That is a policy about how many of a story's stills the cut keeps, not a layout rule, and it waits for the owner.

### GAP-37 · A beat row that said `enabled: false` still bid — **closed**

`negotiate_beat` skipped a form only when it had no geometry, so a registered form could not be switched off in data. A row that states `enabled: false` now does not bid; `test_curated_jut.py` pins it.

### GAP-38 · Real-night tests are minutes each and some pins are stale — **open**

`test_curated_stories_phase2` (two tests) and `test_curated_short_entry_landings::..._legacy_remainder_rows_stack...` are red at the baseline: the last pins 17 "More" rows and the page now prints none (the More page was redesigned). A 120-test selection that touches the real night takes 15 minutes. The pure forms of these laws (fixture stills, no compose) are the fast kind; the real-night pins want a refresh by whoever owns the More page.

### GAP-39 · The cut window and the once-rule leave a story few pictures — **open (finding)**

Measured on the 2 Dec night; the loss is not a bug in the stream. Story `06f24d` states 107 blocks and 35 pictures; the editor's window is blocks 3–10 (start 3, end 9–20 across its pages) and 7 of its files were already `drawn` by the card, plates and covers, so a body picture in the window prints its words only (the once-rule). `140647` and `32d4b4` show the same shape (window 8–19 of 26; 0–7 of 111). The window is chosen by reading time, blind to where the pictures are. **Foundation to build:** the window negotiates with its material (ADR-0121): where the editor has the choice of end block, a block that carries a measured, undrawn picture is a better end than a paragraph. That is an editor-side change (`end_block`), and it feeds every picture form. Not started; the room (DK0554) goes first.

### GAP-40 · A room has one fixed shape; it cannot choose its forms from its material — **open**

Found 5 December while mocking the followed topic's room (`harness-local/agent-workflow/studies/room-light/forms.html`, sheets f1b, f1q, f1p). The room's zones (beams, collation, timeline, thread, queue, ledger) are each right for one shape of material, and a quiet day, a hobby and the wire want different sets. Today a room is one page shape in Python. A form registry would let a desk row state `needs` (data the form requires) and `preference` (order), and let the negotiation pick by measured fit, so a topic row, not code, changes the paper. Second consumers to prove it: World (wire only) and a hobby (own sources).

### GAP-41 · No story knows an earlier edition's story — **open**

"Since Friday" and a thread of linked stories need the previous editions' stored plans: ids, cluster titles and outlets. The composer reads none of them. Derivation (shared entities and title words) belongs in one place, stated as a reason, with the match threshold a style row.

### GAP-42 · A Google News story has no per-outlet headlines — **closed (answered)**

Checked 5 December on `room-wire-2026-12-02.json`: a story carries one title, the origin URL, a summary, `coverage.outlets` (names) and `coverage.position`. No headline per outlet, so a collation block cannot print from the wire. The wire room instead shows breadth (a mark per outlet), who is covering, when it broke and what is also moving. Collation stays a block for sources that do carry several titles.

### GAP-43 · A picture has no measured subject, so a room cannot crop or mask it by fit — **open**

Mocked 5 December (`studies/room-light/forms.html`, sheets pa, pw, pm). Picture-through-beams, picture-through-the-word and the hung picture each need to know where the subject sits in the still: a centre crop of the same photo showed sky and one wheel inside the letters of "F1". The engine stores `shot_fit` for rectangles only. A subject box per still (measured once, stored with the picture) would let a ground negotiate by fit and fall back to the word ground, with the reason in the colophon.

### GAP-44 · A room is built from blocks that exist only in a prototype — **open**

`harness-local/agent-workflow/studies/room-light/room-engine.js` holds the shape the engine needs: a block (`data -> drawing`, width-agnostic), a kit row (palette, ground, one unit mark, instrument skins, variants), a negotiation that measures each block and drops what does not fit with a `{kind, code, params}` reason, and a contrast audit. None of it is in `backend/app/curated`. Carry forward: the block registry, kit rows with palette variants, measured packing, and the audit as a test.

### GAP-45 · A `marks` part can only count an episode — **open**

Found 6 December reading `blocks.json` for the room. The `marks` primitive draws one square per `episode.of` (see the `previously` block and `flow/marks.py`); it has no way to count another fact. A breadth mark (one per newsroom, `facts.coverage.count`) or any other "one mark per unit" needs the count bound as data (`"of": "{item.coverage.count}"`), with the same measured width (`marks_width`).

### GAP-46 · No composition form packs a list of blocks by what fits — **open**

The block language (`stack`, `row`, `flow`, `repeat`, `regions`, `layer`, `board`) can express every block a room needs, and `compositions` rows choose a form per desk, but each form (`feature`, `wall`, `plate`) places its own fixed parts. None takes an ordered list of blocks with a priority and a span, measures each at its width, keeps what fits and drops the rest with a `{kind, code, params}` reason. That is the room form. It is also what a quiet and a busy page need to differ by kind (scale and count), not only by amount.

### GAP-47 · A summary that restates its headline has no fact — **open**

Found 6 December in the room mock (`harness-local/agent-workflow/studies/room-instrument/`). Google News summaries often begin with the title ("Preserving 30 Years of Salon Journalism - Internet Archive Blogs"). A block that prints title and summary prints the same words twice. The mock drops the summary with a reason; the engine has no `facts.summary_repeats_title` for a block's `requires` to test, so every block would redo the string compare.

### GAP-48 · The block language cannot draw a dated axis or a fit-to-measure numeral — **open**

The room's two signature marks need two primitives the language lacks: an **axis** (items placed along a time scale, size by a fact, a labelled ring on the lead), and a **numeral that sets to fill a box** (the lead count at 176-420 px, the topic word as a ground). Both are reusable beyond a room (a release calendar, a race season, a price scale). They are built once, in Python, and every block that wants them states them as data.

### GAP-49 · An instrument has no scale beyond one night — **open**

A tick ruler is honest but relative: 2 newsrooms and 14 newsrooms both span the page. A "ghost" scale (empty slots up to the topic's usual busiest lead) would show how big the story is against the topic's own history. It needs per-topic history from stored editions (the same read GAP-35's "since Tuesday" needs).

### GAP-50 · One form is registered twice — **closed 6 December (5486f5c0)**

Found 6 December adding the `room` form. A page procedure needs two registrations: `flow/desk_pages.py::SECTION_PROCEDURES` (the pour reserves a page by drawing a placeholder section) and `flow/desk_forms.py::PROCEDURES` (the book redraws that page in page space). The room's drawing is one function called by both, but a new form that forgets one prints nothing and states `desk.form_unknown`. One registry, with the section adapter derived from the procedure, would make a new form one function and one row.

### GAP-51 · A room's reasons have no page — **closed 6 December (8ee0ce3f)**

`room.tier`, `room.ground`, `room.rows_cut` and `room.block_dropped` land on the plan with `page_n: 0`, so the colophon cannot say which sheet they belong to or print them next to the desk. The form's reasons need to ride the page they describe (as `page.composition` does).

### GAP-52 · Stale tests were red at HEAD — **closed in part**

Twenty-one tests in `test_curated_desk_forms.py` and `test_curated_desk_flow.py` plus `test_curated_desk_editor.py` were red before the room work, for three stale premises, now repaired: a fixture desk row stated `code` (the field was removed with "nothing routes by a name"); expected desk lists omitted `world`; two tests expected a desk tail line that `flow/desks.py::more` no longer prints by the owner's 1 Dec ruling. Still red at HEAD and not repaired (own tasks): `test_a_desk_plan_opens_each_section_once...` (the desk head's detail line reads `1 story · 1 min`, the test computes `2 stories · 1¾ min`), the two `test_a_captured_days_desks_print_in_order_and_every_item_once` (the critic's `once.twice`: an item prints as a feature and again in More on the 16 Nov night, a real defect), `test_a_desk_paper_does_not_print_more_than_its_sitting[a4]` (1 edition over the sitting on 28 Nov), and the stale `tokens.generated.css`.


### GAP-53 · The picture pool is starved before taste: only body stills are offered — **open**

> Spec: TASK-DK0556 (C1). GAP-54, 55, 56 are its C2, C3, C4.

Measured 6 December on the dev edition 0f4a8ede (probes `harness-local/probes/beat_diag.py`, `pool_diag.py`): the pool holds 262 items, 229 body picture blocks and 90 videos, yet the beat negotiation was offered 4 stills. `flow/beat/offer.py::edition_stills` offers only body image blocks of the ten stories the editor ordered; a video's picture is the payload's top-level `image`, so all 90 thumbnails are never offered. The room has the same blind spot: its picture ground can only come from what is offered. Fix direction: one offer of "every picture the material has" (body block, top-level image, best probed form), measured once, that beats, rooms and walls all read. Falsifier: a pool of videos alone offers its thumbnails.

### GAP-54 · The print-density floor refuses the probed rendition — **open**

`art.rendition.below_density` ×10 on the same plan: cells print the 480×360 `hqdefault` although ingest probed `maxresdefault` 1280×720 into the payload (`best_form`), and 1280×720 still fails a 1.4-density box (needs 1418×798), so the dramatic shape falls back (`form.next_best_shape_after_photo` ×5, `crop.gave_back`). The ask should size the box to the best probed rendition and state the density it reached, not fail the shape.

### GAP-55 · Dramatic beats are rationed by constants — **open**

`beat.json`: `leaf_cap: 1`, mosaic, step and `room_wash` off. Desks compose after the beat negotiation, so a watch desk's cinema material never meets the cinema forms. The pool, the cap and the order are one negotiation that should see desks' material (laws 1 and 2).

### GAP-56 · Open art errors print instead of refusing — **open**

Same plan: `ghost.absent` ×6, `ma.unplanned` ×4 (26-31 % unplanned air), `legible.below_floor` ×7 (type on art with no scrim, contrast 1.18-3.4 against 4.5). The critic names them; the composer does not act on them. A finding rated error should send the page back through the negotiation.


### GAP-57 · A ledger is the room read closely, and it is not a form yet — **closed 6 December (454ba2d4): `RoomSpec.mode: ledger`**

After the room the stories it cut print as the desk's generic rows (`rows_stock: false` only turns the ground to daylight). On 2 Dec A4 p17 holds four rows over two thirds of empty sheet, with no gauge and no continuing head. Direction: a `ledger` page form that shares the room's ranked-row drawer (one module, two consumers) and negotiates its row size by measured fill. Spec: DK0554, M1.

### GAP-58 · A ground glyph is placed by a constant — **closed 6 December: three bands scored by the text they cover**

`room._ground` sets the topic's word at a fixed place: behind the rows on A4, across the subhead on phone. It should measure the free rectangles after the blocks are placed and choose a band, stating it. Spec: DK0554, M2.

### GAP-59 · A picture's subject and luma are not stored facts — **mostly answered 6 December**

Completes GAP-43: the room cannot offer a photograph as its ground until a still states `subject {cx, cy, w, h, confidence}` and `luma {mean, p5, p95}` as facts measured on bytes already fetched. Spec: DK0554, M3.

### GAP-60 · A text `limit` cuts silently — **open**

`flow/form_primitives._lines(limit=N)` drops lines past N with no mark, so a headline or summary ends mid-sentence (the room's phone rows lost "long-term problem remains", 6 December). The room now prints titles whole and ends a cut summary on "…" (`ellipsis=True`); the wall, feature and plate callers still cut silently. Direction: make the ellipsis the default and let a caller opt out, with a test over every caller.

### GAP-61 · A form's leftover prints as plain rows after it — **open**

On phone the ledger seats 4 of 9 rows and the pour prints the other 5 as the desk's generic list on the next page. A form that has more material than a page should ask for the pages it needs (negotiated against `page_cap`), not hand the rest to a different drawing. Direction: a ledger composition with `pages: auto` up to the cap, each page a ledger.

### GAP-62 · A long colophon row value crashes the page — **open**

A `colophon.page.*` sentence of about 80 characters raised `OversetError: ... wider than the 0 px measure` in the colophon furniture instead of wrapping. The row's label column should never take the whole measure. Worked around by a shorter sentence; the cause is in `furniture/colophon.py` row layout.

### GAP-63 · The same story prints on two pages of a desk paper — **open**

Seen 6 December on every real `-desks` day when `once` counts a form page's stories (`room-wire-2026-12-02-desks`: a news story in the body, p6-7, and again in More, p24; a video in a rundown row, a wall and its tape). `test_curated_desk_flow.py::test_a_captured_days_desks_print_in_order_and_every_item_once` was red before the room work; the cause is in the band and More code, not the forms. Also red since before the room: `test_a_desk_paper_does_not_print_more_than_its_sitting[a4]` (the 28 Nov events desk edition states 13.5 minutes and prints 3747 words, limit 3695) and `test_curated_word_cut::test_a_cut_is_recorded_as_numbers_not_the_words`.

> GAP-59, 6 December: the facts exist (`PictureFacts.capacity.subject` with `confidence`, `focus`, `quiet_region.luma`, `palette`). The room's photo gate reads focus and subject confidence and proves contrast by arithmetic on the Look's inks, so no new measure was needed. What stays open is that most items carry no `subject`; the room then needs `focus` and states `no_focus` when it has neither.

### GAP-64 · A form cannot be proved on a real night without a picture in the warm cache — **answered 6 December**

> `scripts/page_png.py --lend TARGET=DONOR[@DAY]` copies a donor's picture facts and payload image onto the target in a throwaway day, and borrows the donor day's measured overlay. The photo ground is seen on 2 Dec A4 and phone (`harness-local/evidence/room-sheets/room-2026-12-02.png`). The original text follows.

The room's photo ground is proved by fixtures (`test_curated_room.py`): a measured 2400x1600 picture takes the sheet with contrast at least 4.5, and each failed gate names itself. The real 2 Dec night has no picture in its lead cluster (Google News items carry none), so it prints the word with `why: no_picture`. A visual proof needs a night whose lead story has a cached, measured picture; `scripts/page_png.py` serves only warmed pictures and a corpus day cannot be overlaid with one by name. Direction: `page_png --overlay <json>` to state a picture for an item in a throwaway copy of the day.

### GAP-65 · A short ledger leaves its sheet 40 % empty, and nothing fills it — **answered 6 December**

> The ledger row states `axis: true` and `ground: word`. A ledger whose slack holds the axis (`axis_px` + `gap_px`) sets the room's own axis block at its foot and states `room.slack {filled_by: axis}`; the topic's word follows by the same band measure. No filler form was needed: the second consumer of an existing block was the answer. The axis's day labels now keep inside the sheet and never land on each other (two stories of one day state it once). Still open: a ledger with fewer than `axis_min_items` stories stays short; the sheet's remaining form for that case (a pull quote) is not built. `room.py` was 828 lines; the photograph moved to `flow/room_photo.py` (669 + 178). The original text follows.

The 2 Dec ledger has four rows and ends at 60 % of the sheet. The tier is the largest that fits, and a form that has no more material has no other move. A page is a negotiation with its material (law 1), so the answer is a second form for the slack (a pull quote, a timeline of the whole desk, the topic's word at full size), chosen by measured fit. Direction: a `slack` parameter on `RoomSpec` that names a filler form by data, with a second consumer on another desk.

### GAP-66 · A room's picture is judged only by size and refusal; a muddy photograph still passes — **answered 6 December**

> The gate `flat` refuses a measured picture under `min_contrast`. The veil is no longer one sheet: it is cut in `strips`, thin (`scrim_open`) where no text stands, and as thick as each text box needs (`floor` for small type, `floor_large` for type of `large_px`+) with a `falloff` toward its neighbours, so the picture shows between the lines. Edges are exact integers and equal strips merge (an overlap paints a row twice and shows a seam). Still open: the veil proves against the lightest pixel the duotone can print, not the picture's own luma; a gradient primitive would replace 64 strips (a contract and reader change). The original text follows.

The photo gate refuses by structured reasons (`no_picture`, `refused`, `too_small`, `low_subject`, `contrast`). It has no "too flat" gate: the glasses photograph passes, then the duotone and scrim leave it a low-contrast ghost. `quiet_region.luma` and `contrast` are measured facts and the unmeasured day carries none. Direction: a `min_tonal_range` gate once the measured overlay states `contrast`, and the scrim stepping from the picture's own luma, not a fixed floor.

### GAP-67 · The ground word has bands but no size: it can print over the last row — **answered 6 December**

> `RoomSpec.ground_max_cover` (0.12) and `ground_steps` (1, .8, .64, .5): when the least covered band is still covered above the cap, the word steps down in size and looks again; no size clear, no word, and `room.ground {ground: none, why: covered}` says so. The original text follows.

On the mid and quiet nights (M5) every band of the room is partly covered, so the foot wins and the word runs 40 px under the last row's outlets line. It is faint (5 %) and still a collision a reader sees. The word is always as wide as the sheet; a negotiation would also offer a smaller size that fits the clear band, or none (`covered` over a parameter). Direction: `ground_max_cover` on `RoomSpec`; above it the word steps down in size, then is dropped with `room.ground {ground: none, why: covered}`.

### GAP-68 · A kept-out story's reason words do not vary by cause — **open** (corrected 6 December)

A single "Cyber Monday deals" story on the world desk printed no page. Reading `flow/more_entries.py`: the reason exists (`more.curated_out`, params `cause: over_page | over_sources | over_source | grouped`, `rank`), and the item was simply ranked 567th, so the engine did nothing wrong. What is missing is words: `reason_text` is keyed by code alone (`more.curated_out`: "did not reach a printed page; the editor kept the sitting to what fits"), so `over_sources` (the desk does not take that source) and `grouped` read as `over_page`. Direction: resolve `reason_text` by `code.cause` first (as the colophon now resolves `colophon.page.<code>.<why>`), in `critic/reading.py` and `dev/review.py`, with one lookup helper both call.

### GAP-69 · A monument that does not fit beside its numeral is dropped, not re-arranged — **answered 6 December**

> `RoomSpec.monument_arrangements` (data, default `beside, stacked`) lists the arrangements; the first that fits prints and the page states `room.monument {arrangement}`. Phone 2 Dec: `14` at 150 px with a full-width tick row; the rows give way to the ledger page. Falsifier `test_a_monument_that_does_not_fit_beside_stacks_and_says_so`. Left: the room's rows are all cut on the phone sheet (`+ 10 more` sits close to the folio).

The original record:

Seen 6 December on the phone frame of the world room (`room-wire-2026-12-02`, 14 newsrooms): the numeral at 150 px leaves 14 ticks less than `monument_min_pitch_px`, so `room._monument` returns 0 and the room falls back to the small gauge (`room.block_dropped {block: monument, why: no_room}`). The law says that when a form does not fit, the layout changes, not the material. A second arrangement (numeral over a full-width row of ticks) is a candidate the room should offer and measure, the way the ledger offers tiers. Not built: it needs the monument to be a list of arrangements in the `RoomSpec` (data), with `beside` and `stacked` as its first two rows.

### GAP-70 · A form that sets figures guesses their ink box — **open**

`room._monument` sets the numeral's ink at 0.14 to 0.85 of its box (`_DIGIT_TOP/_DIGIT_BOTTOM`), measured by eye on one render; the capitals' box (`_INK_TOP/_INK_BOTTOM`) is another guess. The font's own glyph bounds should give both, once, so a numeral and its ticks align by measure on any face a designer picks. Defect seen twice (the ground word at y < 0, the kicker colliding with the numeral): this is the record before a third fix.


### GAP-71 · The desk paper's news desk prints half its items; the every-item-once test is red — **open**

Seen 6 December. `fullstory-2026-11-16-desks`, a4: the plan's news desk holds 39 items and the paper prints 19; the critic's `once.missing` names the other 20 (`once.foreign` 0). The same count (39, 19, 20) appears at `cc6e8761~1`, before the room form, so DK0554 did not cause it. `test_a_captured_days_desks_print_in_order_and_every_item_once` (a4, phone) has been red since. Not a critic artefact: the first missing item sits on no page. The desk editor and the news-desk form (`editor/desk_plan.py`, `flow/desks`) own it. Open question: should the desk paper's More rundown take the items its sitting cuts?

### GAP-72 · The events desk paper states a 13.5-minute sitting and prints 3,747 words — **open**

Seen 6 December. `live-2026-11-28-events-desks`, a4: the desk plan's extent is read 6.5 + watch 7.0 = 13.5 minutes; the legacy plan's is 22.5 + 3.0 = 25.5. The desk paper prints 23 pages and 3,747 words, so the critic's `length.over_sitting` fires (legacy: 0). It is the only red left in `test_a_desk_paper_does_not_print_more_than_its_sitting`. Two causes are possible and not told apart: the desk editor states a smaller extent than the legacy editor did for the same night, or the flow does not cut its desks to the extent it is given. Either belongs to `editor/desk_plan.py` or the desk flow, not to the room.

### GAP-73 · The branch's fast suite carries 66 reds from before DK0554 — **open**

Seen 6 December. `make verify-fast` ran 5,139 passed, 73 failed. The same test ids run on a worktree at `8147b289` (before the room form) fail 66 of them (60 failed, 6 error), so DK0554 did not cause them. By file: `test_curated_desk_corpus` 9, `test_curated_variety` 6, `test_curated_printed_minutes` 4, `test_curated_ledger_fit` 4 (`0.0 == 3.0`), `test_curated_real_pictures` 3, `test_curated_facts_corpus` 3, and about 25 more files with one or two. Most read the private corpus. The gate cannot go green until an owner triages them. The 7 that fail only at HEAD are listed in the task file; DK0554 fixes those.

### GAP-74 · No fixture drives the settle cycle — **open**

Seen 6 December. `test_a_figure_that_flips_its_own_paper_settles_on_the_richer_paper_and_says_so` stopped stating `layout.settle_cycle` at `cc6e8761` (the desk plan now leaves wire rows out of the selector's pool, so the essays fixture settles on two reads without cycling). The test is re-pinned to the no-error, two-reads guard. The `settle_cycle` finding is now unproved by any test until a fixture that oscillates is built.

### GAP-75 · A section rule opened on a page already spent to its foot — **answered 6 December (residue open)**

Seen 6 December. `live-2026-11-16-desks`, phone, page 16 (a breather): a 1 px rule at y=784 ends at 785; the content foot is 784. It is the only primitive near the foot. `test_a_long_phone_lead_continues_without_crossing_the_foot[30-20]` and `test_no_desk_page_prints_ink_past_the_content_foot[phone]` report it. It first shows at `cc6e8761` only because that desk plan puts a breather on this page; the room does not draw it. The breather furniture (`flow/furniture/breather.py`) owns the fix: a rule sits inside the foot, or the page states why it is exempt.

Answer (6 December): the rule was not the breather's. `pour_section._begin` draws the rule over a new section even when the page is already spent to its foot; the section then moves on and the rule stands alone, a pixel past the foot. It now draws no rule when `page.y + 1` would pass the foot. `[30-20]` of `test_a_long_phone_lead_continues_without_crossing_the_foot` is green. Residue: `[80-45]` of the same test shows `(27, 'body', 3)` and `(27, 'rule', 9)` past the foot on live 16 Nov, phone: a body line and another rule from a different path. Diagnosed in part: page 27 is a More page (`more:desk:news`) whose one text body block runs y=220..787 (3 px past the foot, 784) with its trailing rule at y=792. It is the More form's own block height, not the section rule. Owner: `flow/furniture/more.py` and the pour's last-block fit.

Addendum to GAP-73 (6 December): `test_only_the_composed_desk_s_pages_move` was red at HEAD for `day-2026-11-30-refetched` only (`day-2026-12-01-refetched` matched, 26 pages, 0 moved). The world desk is a wire room since `cc6e8761`, so the news pages from p11 on reflow, 2 pages are new, and the cover and contents print new page numbers. I refreshed that night's digest in `tests/page_compositions_baseline.json` (12-01 untouched, so it still judges the engine); this is the same refresh the oracle took for the listing's reach.

### GAP-76 · A feature page's card has no floor against a title that fills the room — **open**

Seen 6 December while testing `FeatureSpec.card_trim_bleed`. With `title_floor_px` 90 and a long title, `feature_page` places the card at a negative `y_px` and the compose fails on `Primitive.y_px >= 0` (also with the parameter off). The title fits first and the card takes what is left, with no floor. Not a current paper (the house floor is 44), but any desk row that raised the floor would fail the whole edition, not its page. A page that cannot place its card should say so and print the title alone.

Closed in passing (GAP-73): `test_curated_screen_print.py` read feature and wall reasons from the paper's `findings`; they ride their pages since GAP-51. Two of the 66 baseline reds were this stale read and now pass.

### GAP-77 · A page can print no running head by design, and the ghost test names it an error — **open**

Seen 6 December on the live 5 Dec edition, a4. A page the pour opens by overflow named no section, so its head printed the rule and no words; six `ghost.absent` findings. Fixed: `furnish_run` carries the name from the page before (`tests/test_curated_head_carry.py`); pages 4, 6, 9, 10 and 11 now print their head and the six runs fall to three. The three left are pages that draw no head words by design: the contents page (p2), the YouTube desk's two whole-sheet pages (p14, p15: a feature card trim to trim, a wall) and the More back pages (p17, p18). The critic charges them as `ghost.absent` on this edition and not on the corpus nights, so it does not read a page's own statement that it is a sheet. Art-direction §4 wants a head after the opener, and the cinema page wants the sheet: that is a law to settle (a page states "I am a whole sheet" and the critic reads the statement, as the rest page already does through `beat.sheet_sections`), not a fix to make by printing a head over a picture.

Addendum to GAP-77 (6 December): the head carry changes the real nights too. On `day-2026-12-01-refetched` (6 pages) and `day-2026-11-30-refetched` (7 pages) the continuation pages printed a head rule with no words and an empty folio; they now say `News`. The critic did not charge them there (it charges them only on the live edition), so the defect was invisible to the gate. `page_compositions_baseline.json` is refreshed for both nights, the moved pages inspected: the only differences are the head label, the head rule and the folio. A rest page keeps no name (the owner's rule of 5 December): the carry applies only where a head prints.

Answer to GAP-77 (6 December): the ghost test now reads a page's statement. `ghost._is_sheet` exempts a page whose section is a back room (`BACK_MATTER_SECTIONS`) or one the style names in `beat.sheet_sections`; `watch_grid` joins `breather` there (a data row). `test_ghost_reads_a_page_that_states_it_is_a_whole_sheet_or_a_back_room` proves the exemption and that a reading page still owes its head. The live 5 Dec a4 keeps one `ghost.absent`, on the contents page (p2): its head words print (`In this edition . 3 desks . 11 1/4 min to read`) but unstamped, and the service's stored finding disagrees with a fresh `critic.check` on the same paper (which returns none). Two critic runs state different findings for one paper: not diagnosed.

### GAP-78 · A story's tail page prints 69 words under a half-empty page — **open** (diagnosed 6 December)

Live 5 Dec a4: `ma.unplanned` on p4, p9 and p11 (26-31 %). The negotiation already ran and each refusal is in the ledger, so none of the three is a missing rule; each is a hole no offer fits.

- **p4** (the lead's tail): 69 words in one column, 53 % of the page empty. `page_end.band_form`: spotlight `band_too_tall` (its picture is cut for the full measure), rows and briefs `no_window`; `designed_air` states the choice and the critic does not read it. The settle ladder tried endings 5 and 6: the editor's window offers no ending that ends the story on p3, so p4 keeps 20 or 11 words, and `keeps_pages` refuses the cut (words lost to layout, ADR-0121). The one unrefused route is to let p3 absorb the 69 words (the lead's picture yields about 160 px).
- **p9**: side picture in column 2 (511 px) leaves 500 px under it; the side offer asks once and does not ask again for the room it leaves.
- **p11**: the rows band slides to the foot and leaves a 290 px hole above it; a form's row count cannot grow to the hole.

Foundation, not three fixes: a page-end offer should ask again for the room it leaves (a second offer under the first; a spotlight whose picture is cut to the hole; a tail absorbed by the page before). Falsifier: the live 5 Dec a4 critic count (3 `ma.unplanned`) must reach 0 with no `designed_air` on a page over the floor.

GAP-78 progress (6 December): the page end now asks again for the room an offer leaves. (1) A side picture's column takes a band at the column's own width and height, the windows read as the column's area share (`page_end.fill_last_page`, step 4b). (2) A band form that states `rows` stacks whole rows in any column count (`band._rendered`); the `rows` form states 3 (`rules.json`). Live 5 Dec a4: `ma.unplanned` 3 -> 1 (p9, p11 gone). Falsifiers: `test_the_room_a_side_picture_leaves_is_asked_again`, `test_parameter_band_rows_stack_pairs_into_the_hole` (both fail without the code). 80 neighbouring tests green; the corpus oracle did not move. Open: p4, the 69-word tail page.

GAP-78 correction (6 December), Option A measured and refused: p3 cannot absorb p4's tail. The tail is 324 px of 306 px-wide text (two paragraphs of 54 px and one of 216 px); p3's picture is 205 px, so absorbing it means dropping the lead's picture to save a page, a worse paper. The other lever, a larger `rows` band for p4 (`rows` max_share 0.60, `rows` 5), was measured too: it prints on p4 and starves p9 and p11, because the More pool of the live night holds 9 stories, and `ma.unplanned` stays at 3. The pool is the budget: three holes of this size need about 14 stories. Remaining design question: allocate the pool across holes by need (the emptiest page first, each hole its smallest legal band), or change the layout (a horizontal spotlight; a two-column tail). Not done; the committed state (`d9d29b17`, 1 `ma.unplanned` on the live a4) stands.

GAP-78 Option 1 built (6 December): the pool is allocated, not raced. `page_end.fill_last_page` lists the foot bands and the column asks (the room under a side picture) in one candidate list; a foot band's air is now the room it truly leaves (a band anchored to the foot slides down and leaves its gap above, which the old estimate called legal). It then measures every order of asking for up to four holes (`POOL_ORDERS_MAX`, 4! orders, each state measured once) and prints the one that leaves the paper the least air, by the air every hole keeps in all. Live 5 Dec a4: 1 `ma.unplanned` (p4); with `POOL_ORDERS_MAX = 1` (the sorted order only) the same night prints 2, because p11's rows band takes the stories p9's column needed. 84 neighbouring tests green. No unit falsifier yet: a fixture where the order decides needs two holes that want different amounts of one pool; the live night is the evidence. p4 stays open: no band fits its 53 % hole at any allocation.
