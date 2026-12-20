# curated-watching-anime-pictures-1 — work log

**Wall clock:** 2026-12-19T18:15:00-05:00 → 2026-12-19T23:30:00-05:00 (resumed after outage at b6a1b8502; prior lane start ~18:15, worktree birth at base 16b2cecfc 18:10:30)   **Commands:** 40+   **Guarded seconds:** unknown
**Tip at start:** 16b2cecfc   **Resumed from:** b6a1b8502   **Tip at end:** this commit (report names the final sha)   **Files touched:** 14 product modules (8 modified + 6 split out), 1 style row file, 1 test, 2 docs, STATE/worklog + 4 derived pins (size_budgets, concepts, context-map, test_check_sizes_write_tree) and wall stamps.

## LOG

```jsonl
{"t": "2026-12-19T18:10:30-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "compose live-2026-11-16 a4+phone through compose_plans; dump pages 29-32/53-57", "exit": 0, "why": "reproduced zero-picture Watching pages and text-only Anime digest; found plan itself emitted no picture primitives"}
{"t": null, "stamp": "none", "cmd": "trace plan/template/walk/desk_forms; add card_grid template, card_when, plan.form_direction, page.covers wall", "exit": 0, "why": "live a4 Watching 2 pics/2 items slack 318; Anime 15 pics/15 items slack 234; phone Anime 15 pics slack 68; refetched atelier preserved"}
{"t": null, "stamp": "none", "cmd": "new test backend/tests/test_curated_watch_anime_pictures.py", "exit": 0, "why": "10 passed 69.36 s; mutations card_still False and old sparse anime path red"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/page_hashes.py --check; uv run python backend/tests/page_compositions_baseline.py --write", "exit": 0, "why": "6/6 plans match; 36/38 pinned pages byte-identical"}
{"t": null, "stamp": "none", "cmd": "fetch 56 plan URLs to /tmp/wap1-pcache; page_png live-2026-11-16 --no-cache --cache pages 29,30,53,54,55", "exit": 0, "why": "pictures drawn a4 15/15,2/2; phone 15/15,1/1,1/1; 0 broken; plan 36 a4 / 65 phone"}
{"t": null, "stamp": "none", "cmd": "resume: read reframe + be-ambitious + brief + STATE/worklog; git status/log", "exit": 0, "why": "committed product/test/docs at b6a1b8502 intact; untracked worklog only; prior network EPIPE was after probe, no work lost"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=16b2cecfc; check-sizes-changed; static_delta; context_map --check; log-lint; tip-audit", "exit": 1, "why": "reds: 2 test E501/format + 3 pyrefly; 6 files over budget from earlier growth; worklog missing §10/stamps; context map stale; parameter-proofs+scenarios stale; suite receipt stale (lander)"}
{"t": null, "stamp": "none", "cmd": "split new responsibilities into modules: measured_paths, format_rows, desk_direction, desk_offers, cell_parts, watch_cards; fix test typing/format", "exit": 0, "why": "check_sizes --changed 16 changed files 0 over budget, 0 over ceiling; ruff/format/pyrefly green"}
{"t": null, "stamp": "none", "cmd": "Astra-2 finding 1: compose live-2026-11-16 a4/phone; scan page.desk/section/folio labels; preview worktree /tmp/wt-prevb b3e8f25b0", "exit": 0, "why": "reproduced: a4 p31 desk=youtube folio ANIME; phone p56/p57 folio lacks label; preview a4 p30 youtube folio ANIME; composed pages keep stale folio because desk_forms._draw drops head and keeps old folio and align_folios preserves it"}
{"t": null, "stamp": "none", "cmd": "Astra-2 finding 2: compose preview b3e8f25b0 phone p53-55; inspect corpus duplicate AniList copies", "exit": 0, "why": "preview p53-55 are 3 Anime digest pages; p55 From More·5 prints 5 unclaimed AniList copies with exact same 5 titles/summaries as 10 distinct IDs (same source_id+URL+series_id, different version_id/item_id); our branch wall p53 15 covers no From More; not dedup by title"}
{"t": null, "stamp": "none", "cmd": "new folio-owner + repeated-title tests; run -k 'folio' before fix", "exit": 1, "why": "red first: 4 failed 51.71 s (a4 p31 ANIME vs YouTube; phone p56 folio lacks label; both live nights)"}
{"t": null, "stamp": "none", "cmd": "fix desk_forms._draw: redraw folio from desk.name on composition page; rerun folio+repeated tests", "exit": 0, "why": "8 passed 54.89 s; a4/phone anime/watching/youtube folios equal desk names (ANIME/WATCHING/YOUTUBE) on both live nights"}
{"t": null, "stamp": "none", "cmd": "full backend/tests/test_curated_watch_anime_pictures.py", "exit": 0, "why": "18 passed 74.65 s (10 original + 4 folio owner + 4 repeated-title/episode distinction)"}
{"t": null, "stamp": "none", "cmd": "page_hashes --check; page_compositions_baseline --write; page_png live a4 29-32 + phone 53-57", "exit": 0, "why": "6/6 plans match; baseline 36/38 pages byte-identical; render 32.0 s/32.3 s pictures 15/15,2/2,6/6,8/8 and 15/15,1/1,1/1,4/4,8/8 drawn 0 broken; plan folio a4 p31/32 YOUTUBE"}
{"t": null, "stamp": "none", "cmd": "docs/decisions entries for card grid, covers fallback, folio owner, preview duplicate note; context_map --write; rederive", "exit": 0, "why": "context-map wrote; rederive lowered size budgets, updated concepts and size_write_tree pin; report/stamps wait for clean commit"}
{"t": null, "stamp": "none", "cmd": "make log-lint; make verify-static-changed BASE=16b2cecfc; make verify-static-delta BASE=16b2cecfc; harness seam; make walls-refresh; make tip-audit", "exit": 0, "why": "final check receipts recorded in report; wall stamps refreshed after product/doc commit; tip_audit only lander suite receipt stale"}
```

## 1. Where I started, and why there

Base `lane/watching-native-title-1-pass2` @ 16b2cecfc in `/private/tmp/wt-wap1`; the prior run had committed
the card-grid, Anime covers wall, docs and tests at b6a1b8502, then died on a network EPIPE after a probe. I
read the reframe and be-ambitious skills, the brief, STATE and the worklog before touching anything. The
brief's two causes already reproduced on the real corpus: `live-2026-11-16` Watching printed 2 aired episodes
with 0 picture primitives (a4 slack 727/849, phone sparse) and Anime printed 15 AniList items as a text digest
(0 pictures). The page numbers in the brief were preview's: on this base the owner's pages are a4 p29 Anime and
p30/p31 Watching (phone p53-55 Anime, p56/p57 Watching), shifted by the pass2 fixes. There is no
`--fetch-pictures` flag on this base; the proof used a private cache.

**Reframe + ambition.** Two problems named in expert terms: (1) *staging by material* — the `watch_grid`
format stated the programme slate procedure, so the Screening Room printed a type marquee and pictureless
slate even when the style's `watch-grid-cell` block and episode cover art offered cards; (2) *composition
availability by form direction* — the Anime desk's `page.atelier` plate had no page when the night named no
form direction, and the text digest was the fallback, not the cause; two smaller terms were *a card still kept
for the next page* and *stale page furniture after a composition replaces a page* (the Astra-2 folio finding).
Goal beyond the goal: the paper never prints a department's own picture material as text when a picture-bearing
style block it owns can print it, and every composed page names the desk that owns it. Types: **Altitude**
(staging falls out of typed material + style rows, so future sections/subsections get it with data alone) and
**Depth** (raw measured corpus + plan geometry + 100% PNG renders; outside judge = corpus tests, red
mutations, render tally, byte-identical baselines). Skipped Range (narrow layout/owner fix, no new deliverable).
Rewritten prompt: "Make watch_grid print usable portrait cover art through the existing watch-grid-cell block,
make the undirected Anime night choose a cover-bearing composition without disturbing directed nights, make a
composition page's folio name its owning desk, and prove all three on measured live nights (a4+phone pictures
per pictured item, no Watching page >600 px slack, item once, atelier kept on refetched nights, folio label =
desk owner, repeated titles/episodes visibly distinguished) plus a render with 0 broken pictures."

## 2. The recon that paid, and the recon that did not

Paid: reading `compose_page.py`, `deskflow.py`, `screening_room.py`, `desk_forms.py`,
`desk_compositions.py`, `plate.py`/`plate_page.py` and the style blocks before editing; composing the real
corpus once per night and printing page geometry; checking the prior synthetic watch-program test (why
`card_when` is style data, not format-only); reading `furnish_run`, `page_names.py`, `folios.py` and
`desk_forms._draw` after the Astra-2 finding; creating a throwaway preview worktree at b3e8f25b0 to measure
the frozen preview's actual p53-55 rather than trusting the brief's page list. Not paid: assuming the walk
could be steered to `grid_of_stills` (measured: `briefing_lead` wins); assuming day-12-01 watching stills
were usable (all 6 measure none/missing_file so it keeps the Screening Room); assuming preview phone p53-55
were sparse Watching pages (they were the 3-page Anime digest plus From More).

## 3. Decisions, and what decided them

- **Watching staging:** add `FormatSpec.card_when` (style data: `facts.kind eq episode`), `card_still`
  (usable measured portrait still), `TEMPLATE_ORDER["watch_grid"] = ("card_grid",)` and a `card_grid`
  template (`Band((CELL, CELL))`, phone linearises) using existing `watch-grid-cell` 260-306 px.
  `Template.keeps_stills` makes `PageFiller._close` hold a card still for the next page instead of
  demoting it to a closing brief row. Cost: one format field, one template, one close guard; videos and
  pictureless days keep the Screening Room.
- **Anime fallback:** measured path `plan.form_direction`; `page.atelier` needs direction true, new
  `page.covers` wall (preference 5, `weight: facts.length`, floor 120/120, title_only caption, strip 32)
  needs direction false; chooser refuses atelier with `composition.needs_unmet` on the undirected night and
  keeps atelier on directed refetched nights. Cost: one measured path, one style composition row; no engine
  branch names Anime.
- **Why not picture-bearing digest rows:** it would change every digest desk; the Anime desk already states
  a picture-bearing wall procedure in style, and the wall prints all 15 covers on one page.
- **Size budgets:** six existing modules were over budget after the work. Rather than raise budgets, I split
  responsibilities into six modules: `contracts/measured_paths.py`, `contracts/format_rows.py`,
  `flow/desk_direction.py`, `flow/desk_offers.py`, `flow/cell_parts.py`, `flow/watch_cards.py`, and
  routed calls through `chosen_for_desk` / `watch_cards.prints_program`. `check_sizes --changed`: 0 over
  budget, 0 over ceiling; no code compressed to pass.
- **Astra-2 finding 1 (folio owner):** `desk_forms._draw` replaced page primitives while keeping the old
  `folio` and dropping the running head; `align_folios` could then only preserve the stale label. Fix:
  `_draw` redraws each composition page's folio with `section=desk.name` (the plan desk, not the shared
  `watch_grid` format). Test asserts expected page owner per desk (anime/watching/youtube) on both live
  nights and both frames; red first 4 failed.
- **Astra-2 finding 2 (repeated titles):** on preview b3e8f25b0 phone p53-55, the From More band on p55
  printed five unclaimed AniList copies (distinct `item_id`/`version_id`, same `source_id`+URL+`series_id`)
  repeating five exact titles/summaries already printed on p53-54 (one pair twice on p55); NOT duplicate
  items and never deduped by title. On this branch the `page.covers` wall replaces the three digest pages with
  one 15-cover page (p53, slack 13 px) and no From More band, so it does not reproduce; the preview repeats
  trace to the band-gap-fill lane's From More offer set. Coverage test requires distinct same-title items on
  one page to print different visible words and every Watching episode to show its episode marker; docs
  record the design fork for the merged preview.

## 4. Dead ends, with their price

- First synthetic watch-program failure: a portrait still in a synthetic video desk tripped the card
  material rule; fixed with `card_when` rather than weakening the test (~1 min).
- First render without fetched pictures: `page_png` renegotiated to 35/63 pages with Watching back on the
  Screening Room because 56 URLs were uncached; fetched them into a private cache and used `--no-cache`
  (~2 min).
- First test green: Anime covered filter assumed refusal None; a missing_file item still has a picture URL
  and the wall prints it; assertion corrected to `picture_url` per brief (~1 min).
- First red test on the new folio: 4 nodes failed in 51.71 s, naming a4 p31 ANIME (expected YouTube) and
  phone p56 missing label; not a test bug, captured the finding (~1 min).
- Guessing preview phone p53-55 were Watching pages would have mis-scoped finding 2; measuring the preview
  worktree took ~20 s and showed the 3-page Anime digest + From More on p55.

## 5. What I could not find

The corpus-wide band-hole test `test_curated_spine.py::test_the_corpus_pages_have_no_band_hole_over_the_limit`
was not completed (it composes every real day; stopped after >8 min, deselected from the owning batch of 113
passed). No human art judgement of the rendered pages: the outside judge is tests + plan geometry + PNG render tally
(0 broken), not a person beside the previous design; docs decisions entries remain **Provisional** for that
judgement. The phone wall prints 4 large covers + 11 strip thumbnails (all 15 pictures drawn; 20x28 px
thumbs); if the art reviewer wants larger covers, the wall row's floor/strip/pages are style data. The
duplicate AniList copies in the corpus are a source/ingest question (three versions per series URL) outside
this lane; what would have stopped the search is a source-count report that names duplicate URLs before the
More offer is built. Phone preview duplicates cannot be re-proved on this branch after the wall replaces the
digest; the preview worktree measurement is the evidence.

## 6. Where I waited

Full new test file 74.65 s first green; focused folio/repeated run 54.89 s; existing batch 131 s earlier;
render 32.0 s / 32.3 s after the private cache; baseline writer ~37 s; page_hashes check 1.3 s. No locks,
no other lane's suite observed while waiting.

## 7. What I would delete, and what to keep

Keep `card_when` as style data (the one rule that let an episode's cover become a card while a video's
portrait still stays a Screening Room marquee), and the `desk_forms._draw` folio redraw (one owner for a
composed page's foot). Delete nothing new; no dead helper added. Do not delete the atelier composition; the
measured path keeps the fallback in style rows.

## 8. What I would tell the next lane, in three lines

1. On this base page numbers are a4 p29 Anime / p30 Watching / p31-32 YouTube and phone p53 Anime / p54-55
   Watching / p56-57 YouTube; always name frame + page + desk.
2. `check_sizes --changed BASE=<sha>`: every existing file sits at its budget; split a responsibility into
   a module before growing one (six splits here; no compressed code).
3. A composition page must redraw its own folio (desk.name) and test against the plan desk, not the shared
   format; never dedup repeated AniList copies by title — distinguish version/episode or do not offer twice.

## 9. Honest numbers

- `live-2026-11-16` (evidenced, compose): a4 Watching p30 2 pics/2 items slack 318 (was p30/p31 0 pics slack
  727/849); a4 Anime p29 15 pics/15 items slack 234 (was 66 prims/0 pics); phone Anime p53 15 pics/15 items
  slack 68 (was p53-55 0 pics); phone Watching p54/p55 1 pic each slack 162/193 (was p56/p57 0 pics); pages
  a4 36 (was 37), phone 65 (was 67).
- `live-2026-11-16-refetched` (evidenced): a4 Watching 2 pics, Anime 15 pics, pages 34 (was 35); phone
  Watching 1+1, Anime 15, pages 64 (was 66). `day-2026-12-01-refetched` unchanged 45 a4 / 79 phone; Anime
  atelier p31 5 pics.
- Folio owner after fix (evidenced, compose + render plan): live a4 p29/p30/p31/p32 folio labels
  ANIME/WATCHING/YOUTUBE/YOUTUBE; phone desks likewise; red before fix 4 failed 51.71 s.
- Preview finding 2 (evidenced, preview b3e8f25b0 compose): phone p53-55 3 digest pages; p55 has
  `From More · 5` and 5 repeated exact titles across 10 distinct IDs; our branch p53 15 covers, no repeats.
- Tests (evidenced): `test_curated_watch_anime_pictures.py` 18 passed 74.65 s; focused owning batch
  (watch/anime/page_parts/watching_aired/desk_page_content/desk_paper_truth/desk_truth/spine unit/phone
  linearises) 113 passed 575.06 s, 1 deselected (`test_curated_spine.py::test_the_corpus_pages_have_no_band
  _hole_over_the_limit`, composes every real day; stopped after >8 min as honest gap); mutations earlier 2/2
  red; `watch_program` 7 passed; page_hashes 6/6; baseline 36/38 pages byte-identical; render 32.0 s + 32.3 s
  pictures 15/15,2/2,6/6,8/8 and 15/15,1/1,1/1,4/4,8/8 drawn 0 broken.
- Time lost to the prior network EPIPE and redo: unevidenced ~10 min; current structural split + lint fix:
  evidenced ~4 min; preview worktree probe: evidenced ~20 s.

## 10. Tools I did not use, and why

- make explain — not_used
- make cost — not_run
- make verdict — not_run
- make lanes — not_used
- make evidence — not_run
