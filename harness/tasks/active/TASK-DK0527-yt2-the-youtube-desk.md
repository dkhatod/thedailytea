---
id: TASK-DK0527
title: "YT2: the YouTube desk at the bold mock's bar (4 gaps: feature rule, print size, print once, wall fill)"
owner: "Dhruv Khatod"
branch: "lane/yt2"
base: "e53278125a3970573a6bcaa868d16e17d8d5666c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "curated"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

On the two real nights (2026-12-01, 2026-11-30), A4 and phone, through the real reader, the
night's YouTube story prints as the desk's feature page at print size, the wall page fills its
measure with one screen dominating, no screen prints twice on the desk's own pages, and every one
of those choices is data with a stated reason.

Done means: the four gaps G43–G46 are each proved by a named falsifier that was red first; the
knob and second-consumer tests exist; the measured pages are shot at 100 % beside
`harness-local/review/yt-bold-2026-12-01`; and no page of another desk moved except by a stated,
ruled change.

## Non-goals

The facts layer (`facts/pictures.py`: a video still's measurements stay dropped — a named gap for
a facts lane). News's routing and subject claims (NW1). The reader and drawing code (FD1b). The
plate machinery and `picture_part.py` (PG2/PG3). The page-end and own-picture crash (IV1). Any
shared contract/ledger edit while the seam is held: `desk_records`, `desk_forms`, `deskflow`,
`desks.json`'s youtube/watching rows, the budget tests, `wall_fixtures`.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The stills' ingest measurements are dropped when `video_still`
  rebuilds a 4:3 payload still at a 16:9 form; carrying them would move the News suite plate, so
  this lane leaves the facts layer alone and reads what the plan holds (the rendition ladder).
  "The strength of the still" is therefore the pixels the still offers at the feature's box, not
  a sharpness this corpus never states for a video still. A vertical video's portrait framing is
  a *content frame* fact the night does not state, so it is a named gap, not a guess from a 16:9
  container (proved on pixels: `bar=pillar` on 3 stills while `video.is_short` is true for 5).
- **Questions asked:** Six were answered by the manager this round. (1) May the facts layer carry the still measurements? — no, a separate
  facts correction with provenance. (2) May the feature's strip be dropped? — accepted as DATA,
  not a ban; print-once is an edition invariant, not a boolean bypass. (3) Is the p18 exhibit
  page YouTube's? — no, it is the News desk's suite plate; News is NW1's. (4) May `size_floor`
  be experimented on? — yes, in-memory/scratch only, both nights, both frames; 0.25 is a
  candidate, not a default. (5) Which scoring? — no rank gate tuned to this night; a stated
  generic objective with the winner reported, held-out controls. (6) Who owns the shared seam? —
  PG3 until it lands; this lane does not edit it.
- **Beyond the ask:** One procedure prints a screen's picture at the size it prints
  (`flow/screen_picture.py`) and one prints its words (`flow/screen_furniture.py`), so the next
  video-like desk (a podcast, a moodboard) gets both pages from rows; and the wall states what it
  could not seat (`wall.overflow`) instead of dropping a screen silently — the defect that lost
  9 of 11 screens on the phone frame.
- **Raw material:** `harness-local/review/yt-bold-2026-12-01` (the approved mock),
  `harness-local/review/paper-now-e5327812/a4/page-18..20.png` (today's pages),
  `harness-local/corpus/measured/day-2026-12-01.json` + `day-2026-11-30.json` (the nights),
  `scripts/page_png.py` plans under `/tmp/yt2/*/plan.json`, ADR-0120, ADR-0121, ADR-0122,
  `docs/drawing-vocabulary.md`, `flow/{feature_page,wall,sheet,stills,picture_width,shots}.py`.
- **Method and tools:** Red-first falsifiers on fixtures, then the real nights through
  `memguard.sh` + `scripts/page_png.py` (never the 7-minute export); critiques at 100 % beside the
  mock; `uv run pytest`, `ruff check/format`, `scripts/check_sizes.py`, `lint-imports`; scratch
  renders for data knobs with an in-memory style override (`/tmp/yt2/floor_ab.py`).
- **Independent proof:** the plan's own reasons (`feature.chosen`, `art.rendition`,
  `wall.band`, `wall.overflow`) read back from `plan.json`; per-frame item manifests (ids, counts)
  compared across A4 and phone; the warm cache's fetched bytes for every form a page prints; the
  unchanged-pages oracle once PG3 repairs it (red at base `e5327812`, proved on a clean worktree).
- **Rewritten ask:** Make the desk's two pages state their own choices as data and prove them
  on two real nights in both frames: the feature is the item the desk's own rule selects, drawn
  from the rendition its box needs; the wall fills its measure with one screen dominating as far
  as the desk's `size_floor` allows; a screen under the floor prints in the band or the page
  states its overflow; and a running time prints as the source stated it.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** the reader at 100 % (a page a world-class art director would
  publish) and the plan's reasons (the colophon).
- **Plausible failure:** a page that fills its box with postage stamps and calls itself full; a
  picture printed at 320 px from a 1280 px offer; the same clip printed twice; a band so short it
  is invisible; a running time printed as `37:00` for a source that stated minutes.
- **Falsifier:** `test_a_screen_prints_from_the_rendition_its_box_needs`,
  `test_the_size_floor_row_decides_whether_a_screen_dominates`,
  `test_a_band_that_cannot_print_says_so_and_is_never_a_sliver`,
  `test_the_band_names_its_channel_under_each_frame`,
  `test_a_running_time_prints_as_the_source_stated_it`,
  `test_the_feature_s_still_prints_at_the_rendition_its_card_needs`; the real nights' shots.

## Plan
1. The screen's picture at print size (`flow/screen_picture.py`) and the wall's ceiling from the
   rendition ladder. [landed]
2. The wall's words at the designer's type rows (`flow/screen_furniture.py`), the sheet's stated
   objective and its band's absolute floor (`flow/sheet.py`), no silent drop. [landed]
3. The feature's rule as rows (held: contract seam), the print-once ledger (held), the desk's
   `size_floor` value (held: PG3 owns the row). [held]
4. Real-night shots, A4 + phone, item manifests, then EVIDENCE.

## Progress
- 2026-12-02 (ruling): **.25 candidate closed 2 Dec: buys fill, loses dominance and pixels, judge
  not better; ship 0.4.** The row's own value stands and no style row changes for it.
- 2026-12-02 (later): the rendition authority is decided and fixed — a printed picture is one of
  its item's own STATED addresses (`Picture.url` plus `PictureFacts.renditions`), the engine refuses
  an address the facts never state, and the real-pictures test reads the fact it documents. The
  `size_floor` candidate is re-judged and REVERSED to 0.4 on the corrected geometry (evidence in
  Claims); PG3's print-once is still unlanded, so the pool it was measured on is duplicated.
- 2026-12-02: task opened by the manager's instruction after the lane had already landed two
  commits (transparency: the work predates the task file). Landed: `75545644` (rendition
  negotiation, wall fill, clock), `1bcaccfc` (falsifiers moved to this lane's own module),
  `0073d6d6` (furniture + sheet split, band floor, overflow reason, type rows read from tokens).
  Held by ruling: feature scoring, print-once ledger, `size_floor` value, every shared contract.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| Every youtube item prints on both frames of both nights | `/tmp/yt2/r6-1201/plan.json` and `/tmp/yt2/r4-{1201,1130}/plan.json` -> each page's picture `item_id`s | 12 of 12 items, 1 Dec and 30 Nov, A4 and phone | the feature's tape still repeats 5 of the wall's screens (G45, ledger held) and the News suite page repeats 3 items (mixed-desk, NW1); neither is fixed |
| A screen prints the rendition its box needs | `backend/tests/test_curated_screen_print.py::test_a_screen_prints_from_the_rendition_its_box_needs` | pass; 1 Dec lead 642x360 from `maxresdefault` (was a 320 px file) | the ladder's top rung is an offer: only the warm cache's fetched bytes prove a form exists (1 Dec warm: 53 urls, 5 fetched, 0 failures) |
| No band prints over the row above it | `test_the_band_never_prints_over_the_row_above_it` (with its negative control) + the overlap probe over `/tmp/yt2/floor-0.25-*/plan.json` and `/tmp/yt2/r6-1201/plan.json` | 0 overlapping pairs on 4 wall pages (both nights, both frames) at floor 0.4 and 0.25 | the paper's own critic has not been run over the composed edition |
| The wall's head states one total, in one unambiguous unit, on both frames | 1 Dec `plan.json` head text | `11 screens · 3 h 04 min to watch` on A4 and phone, same 11 ids | the total is what the page prints, not the desk's whole tape; a page that cannot seat a screen states `wall.overflow` |
| The wall's words print at the sizes its rows and the read floor declare | `test_the_wall_s_words_print_at_the_sizes_its_rows_declare` | pass; the band's 9 px timecode became its row's 12 px | the reader's true glyph widths are not measured here (the composer's metrics stand in) |
| The feature's still is asked at print size through the ladder | `test_the_feature_s_still_prints_at_the_rendition_its_card_needs`; 1 Dec A4 p19 | card 465 px wide from a bigger form (was 320) | the card is bounded by the room above the band; a full-bleed feature needs `_earns_bleed` (a subject the facts do not state — named gap) |
| The desk's `size_floor` row decides dominance | scratch `/tmp/yt2/floor_ab.py` renders (in-memory override) + `/tmp/yt2/critic_probe.py` (the paper's own judge) | **re-judged, reversed:** with the corrected band/floor geometry 0.25 fills 99 % by shrinking the sheet's screens (212 -> 158 px) and printing one 276x155 band frame, while 0.4 seats all 11 at >=212 px with 89 % fill; the critic's badness on the YouTube pages is worse at 0.25 (110292.6 vs 110212.6 on a4, phone identical). Ship 0.4 | scratch only — the row is not edited; the reversal holds for today's duplicated pool and is re-judged when print-once is final |
| A printed picture is one of its item's own stated addresses | `/tmp/yt2/probe_invariant.py <day>` (the real-pictures test's own `_addresses` and loop) on `fullstory-2026-11-16` | base e5327812: 41 pictures, 11 outside; this tip: 41, **0** outside. `test_a_screen_prints_only_an_address_its_item_states` was red first (a CDN `,w_900,` for a picture the facts hold at `,w_450,`) and is green | the module cannot run end to end on this branch: the legacy compose asserts `facts must collapse edge dividers` (`flow/pieces.py:214`), identical at base e5327812 (38 s); and 2 owner-less `data:` SVG plates print on that day, also at base |
| The touched modules are clean under the root gates | `uv run ruff check app`; `ruff format --check`; `scripts/check_sizes.py`; `lint-imports`; `pyrefly check` over the six touched modules; 35 tests | all pass; pyrefly 0 errors in those files | not the whole-repo `make verify-fast`/pyrefly (other lanes in flight) |

## Blockers
- none

## Terminal Status
- **Current state:** IN_PROGRESS — the approved core is landed and green; the feature rule, the print-once ledger and the `size_floor` value wait on rulings.
- **Next action:** shoot both nights A4+phone from `0073d6d6`, read the item manifests, critique at 100 %, then the held items in the order the seam releases them.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
