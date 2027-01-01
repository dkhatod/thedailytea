**TL;DR:** archived 17 December 2026 from `docs/archive/composition-engine-gaps-2026-12.md` GAP-09: the dated red-test snapshot of 7–16 December 2026, history not a live red list — recheck the current revision before trusting a row.

# Composition engine gaps — GAP-09 Known red tests (archived)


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
plan's text lines; regenerated from `app.curated.probes.skeleton`); and a stale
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
| `test_curated_exhibit_corpus.py::test_no_staged_page_prints_past_its_frame[phone]` | page 17 of `fullstory-2026-11-16` and of `live-2026-11-16` prints a `card`-group `picture` 12 px past the folio (y 446 + h 350, foot 784). Identical with and without the coda guard, and `[a4]` is clean | the card picture's placement on the phone frame — a separate offer from the page-end coda. Census: `app.curated.probes.review.read_house_bundles()` over both frames |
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
