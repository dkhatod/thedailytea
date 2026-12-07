---
id: TASK-DK0564
title: "Open a story from its page: a head's title names its item, contents rows turn to their page, external links leave in a new tab"
owner: "Dhruv Khatod"
branch: ""
base: "9e23518e6d408ccd49791d1fd05d9b479f06c7d0"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-07"
updated: "2026-12-07"
---

## Goal

A reader can open a story from the headline the paper prints, turn from a contents row to
the page it names, and leave the paper for a source in a new tab without losing the edition.
Done when the plan states both targets as data (`open_item_id`, `page_ref`) and the reader acts
on them, with a falsifier for each and the live reader observed.

## Non-goals

No geometry, size or style change: the paper composes byte-identically apart from the two new
fields. No schema-version bump (ADR-0094 amendment 01's additive rule). No change to a stored
plan: an edition composed before this task keeps the paper it printed.

## Definition
- **Assumptions and readings:** the ask is three things — (1) a press on page 3's headline does
  nothing, though the paper is a curated edition and the deck below the headline opens the
  story; (2) a press on a contents row should turn to that desk's page; (3) a press that opens a
  source (a YouTube video) should leave the edition behind in a new tab. I read (3) as already
  built (`reader/landing.ts` states it and the live reader was observed opening YouTube in a
  second tab), so the work there is the one same-tab external anchor left (`PlacedSheet`'s
  "Full story, page" pointer) and a check of the live behaviour.
- **Questions asked:** none needed — the three asks are specific, and the one ambiguity (does
  naming a title re-cut the paper?) was answered by measurement, not opinion.
- **Beyond the ask:** state *both* targets as plan data instead of letting the reader infer
  them, and prove the mechanism cannot re-cut a paper. The first attempt (stamp `item_id` on the
  head's title) made the press work and silently changed a real day's route; the ADR records the
  measurement and the split into `open_item_id` / `page_ref`.
- **Raw material:** the live edition (`papers/8454b9df…/editions/1`, `curated/13`, 31 pages),
  its stored plan (`/api/editions/a21454b9…/plan/a4`), which shows three dead heads (p3, p5,
  p25) and a contents page whose rows state no target; `critic/piece._key`; `write.head_primitives`
  (`_NoItem`); `reader/input.ts` (`onArticleClick`); `reader/landing.ts`.
- **Method and tools:** source reading; a fixture composition in both frames (`a4`, `phone`) as
  the falsifier; `git stash create` + path checkout to compare a plan against HEAD+WIP; the real
  reader driven over CDP (agent-browser) with the two attributes injected, to separate "the plan
  states it" from "the reader acts on it".
- **Independent proof:** the composed plan (a test that fails without the fix), the rendered
  sheet (`svelte/server` render test), and the live reader (a press landed on the P13–P14 spread;
  a row stating no page did nothing). A second consumer of each form: the watch feature's title
  card (`feature_page`), the phone frame, and the legacy contents row.
- **Rewritten ask:** "State, in the page plan, the item a story's title opens and the page a
  contents row points at; make the reader act on both; make every external link leave in a new
  tab. Prove the plan carries them and that naming a title does not re-cut a paper."

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** the reader (`input.ts` + `curated/primitives/Text.svelte`) acts on
  the plan's two fields; the paper composes unchanged otherwise.
- **Plausible failure:** naming the head's title with `item_id` looks right and re-cuts real
  papers, because the critic reads `item_id` as membership.
- **Falsifier:** `test_a_page_that_opens_on_a_head_names_the_story_it_opens` (a4, phone) fails
  before the fix and passes after; `test_a_contents_row_states_the_page_it_points_at` (a4,
  phone) and `test_a_feature_row_states_its_page` fail without `page_ref`; a plan diff of a live
  day (HEAD vs this tree) shows only the new fields.

## Plan
1. Prove the dead press on a fixture paper (a4 + phone), then state `open_item_id` on a head's
   title (`leadhead.head_parts`) and on the watch feature's title card (`feature_page`).
2. State `page_ref` on a contents row (contract, `furniture/page.Owner`, `furniture/contents`).
3. Act on both in the reader (`Text.svelte` control, `input.ts` funnel, `planKeyOfPage`).
4. New tab for the one same-tab external anchor (`PlacedSheet`); check `landing.ts` in the live
   reader.
5. Record the measurement in ADR-0147 and here.

## Progress
- 2026-12-07: reproduced in the live reader — p3's `h2` title had no `data-article-control`
  while the deck `h3` below it did; the contents rows had no target at all. Root cause found in
  `write.head_primitives` (`_NoItem`) and `feature_page`'s title card.
- 2026-12-07: first fix (stamp `item_id`) made the press work and moved a real day's route
  (`watching-2026-11-28`: `anime.grid` -> `route.fallback`). Measured, then split the claim:
  `open_item_id` for a press target, `item_id` for print membership.
- 2026-12-07: contents rows state the page they already print (`row_ref`), and the reader turns
  the page through `planKeyOfPage`.
- 2026-12-07: the YouTube press was already a new tab in the live reader; `PlacedSheet`'s
  pointer anchor was the one same-tab external link and now opens its own tab.
- 2026-12-07 (owner asked for the two follow-ups): `lead.not_repeated` now reads the plan's
  print record, not how many primitives name the lead (ADR-0147 §3); the red
  `test_curated_j5_judge` test was the desk WIP adding an Anime desk while `anime.grid` still
  named `watching` — one data line plus a stated `route.fallback.held_by` (ADR-0148). Deriving
  the seat was tried and measured, then refused: two desks hold the route's shape on a real
  day and only a designer knows which one owns the poster >

## Recall

### composition
- d2fb257a-6725-4545-88c7-f286ccdaef00 — a critic reads `item_id` as print membership.

### frontend
- 1c92fde9-09b8-4db6-913e-af6fc46c4ccc — the reader's press funnel is one function.

### tooling
- 51f2448f-3612-4712-b985-e356cce661ac — `git stash push -- app/` reverts the owner's WIP.

## Artifacts
- commits `2b1f7a56` (title/contents/new tab, ADR-0147) and `548aad56` (judge measures
  prints, `route.fallback.held_by`, ADR-0148)
- **not committed on purpose:** `styles/magazine/desks.json` and `forms.json` hold the desk
  split that was already in flight (891 lines: the Anime and Substack desks, priorities) plus
  this task's five data lines — `anime.grid.desk_id: anime`, and the `page.atelier` block moved
  from `watching` to `anime`. They belong to the desks change, not to this one. The two desk
  test files that name the Anime desk (`test_curated_anime_route.py`,
  `test_curated_anime_look.py`) are left with them for the same reason.
- `docs/adr/0147-a-title-opens-the-story-it-prints.md` (accepted by the owner)
- `docs/adr/0148-a-route-states-its-material.md` (proposed)
- `backend/app/curated/editor/route.py`, `editor/direction.py`, `editor/plan.py`,
  `critic/checks.py`, `styles/magazine/forms.json` (one line: `anime.grid.desk_id`)
- `backend/tests/test_curated_open_from_the_page.py`
- `frontend/src/lib/reader/contents-jump.input.test.ts`

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| A page that opens a story on a head names the story its title opens, in both frames | `cd backend && uv run python -m pytest tests/test_curated_open_from_the_page.py -q -k names` | 2 passed; fails before the fix (`(3, 'a1', [(None, 'A title for a1')])`) | the real edition composed before this task still prints dead titles |
| A contents row states the page it prints, for a desk paper and a read paper, in both frames | same file, `-k "contents_row or feature_row"` | 3 passed; fails with `contents.py` reverted | a row the edition gave no page states none, and that is only proved by the control press in the live reader |
| The watch feature's title card names the film it opens | same file, `-k feature_pages` | 1 passed; fails with `feature_page.py` reverted | other page procedures that draw a title were read, not each measured |
| The reader turns to a contents row's page, and opens an item from a title | `cd frontend && npx vitest run src/lib/reader/contents-jump.input.test.ts src/lib/reader/curated-controls.render.test.ts` | 15 passed (5 render, 10 input) | the press with a real composed plan (needs a new edition) |
| The live reader acts on both | agent-browser on `/papers/8454b9df…/editions/1`: title with `data-article-control` -> article opened; contents row with `data-page-ref=14` -> `P14, current page`; row without -> unchanged | observed | the attributes were injected: the stored plan predates the composer change |
| The lead is not called repeated for being named three times, and a lead printed twice still fails | `cd backend && uv run python -m pytest tests/test_curated_lead_not_repeated.py -q` | 3 passed | no shipped style enables the axis, so no composed paper was re-cut by it |
| A route whose desk lost its material states where the material stood | `cd backend && uv run python -m pytest tests/test_curated_j5_judge.py tests/test_curated_anime_route.py -q -m "not slow"` | 26 passed in the worktree; the same test failed until the desk line changed | the data half (`forms.json`, `desks.json`) is uncommitted with the in-flight desk split, so `base..HEAD` alone does not turn that test green |
| The engine change moves no page on a day without anime material | `/tmp/ripple.py` before/after, a4: `watching-2026-11-28` and `room-wire-mid-2026-12-02` | `watching-2026-11-28` keeps 6 pages, 3 form marks move `label`→`numeral`; `room-wire-mid` gains its anime page (31→32) | 2 days sampled, a4 only: the ripple on the second day is the same defect being fixed, and the owner has not ruled on it |
| Naming a title does not re-cut the paper | plan diff (HEAD vs this tree) for `watching-2026-11-28`, a4 + phone | 27 differing leaves: 20 `page_ref`, plus a role/shape difference the tree's own uncommitted style change already carries | not re-measured on a second real day |
| A press on a video still opens YouTube in a new tab, and the edition stays open | agent-browser: press on `a boring video`, then `tab list` | new tab `youtube.com/watch?v=vrk40pZ8Kc8`, paper tab still listed | the paper tab is not re-focused for the reader |

## Progress (desk split follow-up, 7 Dec 2026)

- The desk split (new Anime and Substack desks) landed with the route fix: `anime.grid` names
  `anime`, and `page.atelier` moved from `watching` to `anime`, because a desk that holds the
  shows is the desk whose page the atelier is. `test_curated_anime_look.py` went 0/8 → 8/8.
- `test_curated_page_compositions.py` is green again: the desk references are the Anime desk's,
  and the frozen digest was re-keyed from *page number* to *desk and ordinal*. Keyed by page
  number, one composed desk gaining a page moved every later page's number and the oracle
  reported forty pages "moved" for one page — it guarded nothing the moment a desk's page count
  changed (the same failure its docstring records from `2ce86fb2`). The baseline was regenerated
  against the desk-split paper.
- **Gap recorded, not fixed (G16):** the Substack desk's pages carry the News route's marks.
  Probed by instrumenting `compile_form_marks`: all 261 stamps come from
  `composition._draw_desk` (the recipe pass), and the desk page keeps them after it is
  re-stamped `desk=substack`. Stripping inherited marks from the furniture `draw_compositions`
  keeps changed nothing (the marked primitive is a `label`, not furniture), so that change was
  reverted rather than shipped unproven. The letterhead assertion in
  `test_second_consumer...` is scoped to a desk that states a route, with the gap named there
  and here.
- **Reds left in the owner's WIP, attributed and not touched:** `test_curated_rest_sheet.py`
  (2: the nightly day prints no `breather` section), `test_curated_crown.py` (1), and
  `test_curated_opener.py::test_no_desk_page_prints_ink_past_the_content_foot[phone]` (a
  300 s compose timeout). None of them touches a file this task changed; they compose the
  nightly corpus with the in-flight desk split.


## The four reds, fixed (7 Dec 2026, second pass)

- **A compose was 100 s a desk day, and the corpus tests timed out at 300 s.** The measurement:
  `bundle_of` for `live-2026-11-16-desks` is **1.29 billion function calls, 271 s**; the paper is
  28 pages, so the cost was not the page count. Two pure functions were asked the same question
  tens of thousands of times: `widest_piece_px` **993 030 calls, 1 525 answers** (one body text
  measured 38 262 times), and `echoes_title` **140 051 `difflib` ratios** (the most expensive call
  in a compose, 19 s of 68 alone). Each now answers once: `typeset/lines.py` keeps its
  measurements by (cut, text, size, tracking) and holds the cut it measured beside the answer, so
  a freed address cannot be read as another table; `flow/row.py` memoises the normalised pair.
  **49.2 s → 24.0 s** on `live-2026-11-28-desks`, byte-identical output (the frozen page digest of
  both named nights regenerated to the same bytes).
- **The 300 s timeout was also the wrong read.** `read_house_bundles()` composed all thirty
  captured days to answer a question about six. `bundle_snapshot.reader` now takes the days a
  caller names and `real_cache.build_real_bundles` composes only those, so the opener test reads
  the `-desks` days it inspects: **24 passed in 4 min** where the run before it expired at 600 s.
- **The rest-sheet case pinned one night's variant.** `day-2026-12-02`'s rest used to print a plate;
  after the desk split both dominating stills are printed on the desks' own pages, so the rest
  falls to the run's quote — `rest_item`'s documented second answer. The plate's laws are judged
  where the paper states them (`day-2026-12-01`: the picture at the trim's edge, the words in the
  measure, no running head) and the quote's laws on the 2 Dec night (no picture, a phrase composed
  about the middle). The knob test now holds `beat.sheet_sections` for both variants: with the row
  the page prints no running head and hangs its block; without it the head returns and the block
  sits at the head edge. The 2 Dec quote sat at y 125 of 1 123 with two thirds of the sheet empty,
  so the quote gained the plate's centring — ADR-0088 states the rule for both.
- **The crown case assumed one cast.** The desk split moved `live-2026-11-16-refetched-desks`'s
  equal form to two judged pages (31, 33), and the poured trial now clears **neither**, so the
  floor refuses it: the paper keeps the equal form and states no crown. The case now holds the
  floor's answer both ways — a stated crown stands on a named page the judge no longer calls a
  cast, and a trial that clears nothing leaves the paper byte-identical to the equal form.
- **Three fixtures still named the old desks.** `tests/curated_form_fixtures.ROUTE` said
  `desk_id: watching` where `forms.json` now says `anime`, so the emitter case saw one admissible
  route where the paper states two; the grammar case merged a forms fragment holding a single
  route while `desks.json` names `procedure.board`, so the whole style was refused; the plate-row
  knob asked for a `watching` direction the Anime desk now holds. All three are desk-split ripples
  in test data, fixed in test data.

## Blockers
- none

## Terminal Status
- **Current state:** code, tests and both ADRs committed; ADR-0147 and ADR-0148 accepted by the
  owner. The desk data that completes the route fix is uncommitted, with the desk split it
  belongs to.
- **Next action:** land the desk data (two style files, listed under Artifacts), then restart the
  dev worker, compose a new edition, and press page 3's headline in the real reader.
- **PR:** none yet
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

Run (per the owner's instruction for this session: smart, targeted checks, no gate):

``` bash
cd backend && uv run python -m pytest tests/test_curated_open_from_the_page.py \
  tests/test_curated_contents_desks.py tests/test_curated_more_title_handles.py -q -p no:randomly
cd frontend && npx vitest run src/lib/reader/contents-jump.input.test.ts \
  src/lib/reader/curated-controls.render.test.ts src/lib/reader/curated-controls.input.test.ts
cd frontend && npx svelte-check --tsconfig ./tsconfig.json     # 0 errors, 3 pre-existing warnings
uv run ruff check backend/app/curated backend/tests/test_curated_open_from_the_page.py
```
