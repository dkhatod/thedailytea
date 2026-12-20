# watching-native-title-1-pass2 — work log

**Wall clock:** 2026-12-19T16:38:09-05:00 → 2026-12-19T17:25:00-05:00 (47 min; worktree birth → final checks)   **Commands:** 35+   **Guarded seconds:** unknown
**Tip at start:** 46893505f   **Tip at end:** fad548ea7 (+ this worklog edit and rederived pins; report names the final sha)   **Files touched:** 19 (13 hand-touched + 6 derived pins)
**Stamp anchors:** worktree birth 16:38:09; first fix commit 16:52:12; proof+writer commit 17:01:53; context refresh 17:02:23; pins 17:03:53; wall stamps 17:04:56 (all file/git anchors, not lane-start).

## LOG

```jsonl
{"t": "2026-12-19T16:38:09-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run python - <<'PY' compose day-2026-12-01-refetched frames a4+phone, read vertical primitives", "exit": 0, "why": "blocker reproduced: a4 44/54 h594/648; phone 22.0/11.0 h121/132 on pages 66/67"}
{"t": null, "stamp": "none", "cmd": "fix _vertical leading ratio + ceil floor; pass type_scale=frame.type_scale in desk_parts._render", "exit": 0, "why": "a4 unchanged 44/54; phone 22.0/27.0 h297 and 21.5/26.0 h312 on both refetched nights"}
{"t": null, "stamp": "none", "cmd": "pytest backend/tests/test_curated_page_parts.py (first run with new tests)", "exit": 1, "why": "2 failed 18 passed in 51.20 s: synthetic box test assumed both parts on a4; two-show phone has 4 spines; assertions fixed"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_TEST_TIMEOUT_SECONDS=0 uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_page_parts.py", "exit": 0, "why": "20 passed in 48.68 s (7 old + 13 frame-parameterized/new)"}
{"t": null, "stamp": "none", "cmd": "mutation 1: remove type_scale=frame.type_scale from desk_parts._render, run test_each_frame_reads_its_own_type_cell_and_keeps_the_vertical_leading", "exit": 1, "why": "phone 40.0/49.0 != 36.0/44.0 (A4 token shrunk to 40 px box); restored byte-identical"}
{"t": null, "stamp": "none", "cmd": "mutation 2: restore old line_px*step/size_px loop in _vertical, run refetched-nights and boxes tests", "exit": 1, "why": "3 failed, 3 passed in 43.23 s: phone 22.0/16.0 < 22.0 on both nights and synthetic; a4 still green; restored byte-identical"}
{"t": null, "stamp": "none", "cmd": "cp -cR /tmp/wt-db1/frontend/node_modules frontend/node_modules (same package-lock sha)", "exit": 0, "why": "acquired playwright + vite in 1.6 s (372 MB APFS clone); no npm ci"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/page_png.py --day day-2026-12-01-refetched --frames phone --pages 66,67 --out /tmp/wnt1p2-png", "exit": 1, "why": "first shot; composed cached plan has 75 phone pages so spines are on pages 63/64, not 66/67 (4 uncached pictures renegotiate)"}
{"t": null, "stamp": "none", "cmd": "page_png both refetched nights a4 39,40 and phone 63,64 / 66,67 (four runs with --allow-missing-pictures)", "exit": 0, "why": "4 A4 + 4 phone PNGs at 794x1123 / 390x844; cache hit 3.6-3.9 s; first n1 compose 52.6 s, n2 52.2 s"}
{"t": null, "stamp": "none", "cmd": "PIL pixel analysis of rendered spine crops (plan.json boxes)", "exit": 0, "why": "every glyph cell has ink (11/11, 12/12), 0 ink rows outside its line_px cell, min blank gap 15/17 rows A4 and 7/8 rows phone"}
{"t": null, "stamp": "none", "cmd": "uv run python backend/tests/page_compositions_baseline.py --write", "exit": 0, "why": "new tracked writer: 36/38 pinned pages in 36.8 s; git diff baseline empty (byte-identical)"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=46893505f", "exit": 1, "why": "first run red only at context-map STALE after new module/docs; after context_map.py --write"}
{"t": "2026-12-19T17:02:23-05:00", "stamp": "observed", "cmd": "make verify-static-changed BASE=46893505f (after context-map write)", "exit": 0, "why": "green for 5 python files; 5 files already formatted; pyrefly 0 errors; vulture 0 new; sizes 0 over; comments 0 unmarked"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 46893505f", "exit": 0, "why": "PASS 0 new/0 pre-existing"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 46893505f", "exit": 0, "why": "seam gate passed, executed 2 curated seam checks"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "updated size_budgets (page_compositions 295->273 lower-only), concepts consumers, scripts inventory, size pin; report/stamps green after commit"}
{"t": "2026-12-19T17:04:56-05:00", "stamp": "observed", "cmd": "make walls-refresh", "exit": 0, "why": "parameter-proofs green 45.8 s (17/17), scenarios green 6.1 s (49 cases), 0 of 4 walls stale after"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 0, "why": "0 red on tracked logs before the pass2 log; rechecked after this log added"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_TEST_TIMEOUT_SECONDS=0 uv run pytest -q -p no:randomly --timeout=0 page_parts page_compositions numeral_ink page_hashes watching_aired desk_truth every_item_once", "exit": 0, "why": "100 passed in 417.48 s (0:06:57); shared machine had another lane's suite running"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py && uv run python scripts/check_comments.py", "exit": 0, "why": "sizes 2273 files 1507 budgets 0 over budget (30 pre-existing over ceiling); comments backend 9027/9124 etc below pins"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/verify_changed.py --plan --base 46893505f", "exit": 0, "why": "selects 245 test files (backend+scripts curated contracts): not run whole; owning files run directly, recorded as honest gap"}
{"t": null, "stamp": "none", "cmd": "make tip-audit", "exit": 1, "why": "97/98 pass, 0/4 walls STALE at 68aec126c; only lander suite_green receipt stale"}
{"t": null, "stamp": "none", "cmd": "git merge-tree --write-tree HEAD vs land/land-79, band b47e3955e/54ecb585c, debloat-batch-b-1-pass3 09eee24ed", "exit": 0, "why": "land-79 clean 448e46ead; both band lanes conflict ONLY STATE/context-map/test_check_sizes_write_tree/tip_stamps; debloat B conflicts 8 product files + tests/docs"}
{"t": null, "stamp": "none", "cmd": "owner finding added: compose live-2026-11-16(-refetched) a4/phone, scan letterhead-only body pages", "exit": 0, "why": "reproduced: live-2026-11-16-refetched a4 p27 / phone p52 Anime digest = 3 folio primitives, 0 items, page reason plate.unavailable; anime holds 15 items; a4 lost all 15; non-refetched a4 p29 / phone p53 same"}
{"t": null, "stamp": "none", "cmd": "new corpus test backend/tests/test_curated_desk_page_content.py before fix", "exit": 1, "why": "red first: 8 failed in 45.06 s (both live-2026-11-16 nights, a4+phone: letterhead-only page + Anime page with no item)"}
{"t": null, "stamp": "none", "cmd": "fix desk_forms._draw empty-draw keep-page/drop-blank (removed dead _cap and pages_of, net 0 lines, 619/619); rerun new corpus test", "exit": 0, "why": "8 passed in 48.07 s; a4 p27/p29 66 primitives 15 anime items, phone p52/p53 29 primitives 7 items; page counts unchanged"}
{"t": null, "stamp": "none", "cmd": "page_hashes.py --check && page_compositions_baseline.py --write", "exit": 0, "why": "6/6 plans match; baseline 36/38 pinned pages byte-identical (git diff empty; anime is a composed desk excluded from that baseline)"}
{"t": null, "stamp": "none", "cmd": "pytest related sets after empty-page fix", "exit": 0, "why": "40 passed 7.12 s (desk_forms, refusals, compose_plans, shape_layout); 35 passed 376.57 s (anime_look, screen_print, page_prints_only, desk_flow - captured_days, 3 deselected)"}
{"t": null, "stamp": "none", "cmd": "pytest page_parts + page_compositions + desk_page_content after both fixes", "exit": 0, "why": "35 passed in 179.09 s"}
```

## 1. Where I started, and why there

Lane base `lane/watching-native-title-1` @ 46893505f in `/tmp/wt-wnt1p2` via `git coworktree add -b
lane/watching-native-title-1-pass2`; corpus present (skipped OptMem). Read the brief,
`harness-local/agent-workflow/reviews/watching-native-title-1.json` and the pass1 worklog, then the
two owning modules. The brief's two causes both reproduced on the real night: `flow/desk_parts.py::_render`
built `BlockContext` without `type_scale=frame.type_scale`, and `_vertical`'s width-fit loop re-derived
`line_px` from the previous step (`int(_half_up(line_px * step / size_px))`), decaying the 44/54 ratio to
0.5 across ~44 half-pixel steps. Measured before fix on day-2026-12-01-refetched (frames a4+phone):
a4 p38/39 `desk:watching:part:0` x735 w44 size 44.0 line 54.0 h594, part:1 x15 h648; phone p66/67
part:0 x368 w22 size 22.0 line 11.0 h121, part:1 x0 h132. Page numbers vary with the frame set and
picture availability (review's phone-only compose gave 55/56; page_png's cached compose gives 63/64
and 66/67), so every proof names the frame and page it measured.

## 2. The recon that paid, and the recon that did not

- Paid: reading `_text` (which already calls `ctx.type_scale.spec(role_name, base)` and leaves the
  line_px rhythm) beside `_vertical` showed the vertical path had its own stateful rounding; the
  token sheet's `section.spine` cells are 44/54 A4 and 36/44 phone, and `tokens.json` all vertical
  ratios are >1 (koma.spine 86/110, diptych.spine 11/13), so preserving the ratio can never overlap.
- Paid: `Text.svelte` stacks each glyph at `primitive.line_px`, so the invariant is `line_px >= size_px`
  (a cell cannot be shorter than the glyph). `frontend/node_modules` was absent from the source lane
  and main checkout, but a sibling worktree (`/tmp/wt-db1`) had the same `package-lock.json` sha; an
  APFS clone (`cp -cR`) took 1.6 s / 372 MB and playwright's chromium cache was already on the machine.
  This turned the "render blocked" gap into 8 rendered pages.
- Not paid: assuming a two-item synthetic desk mirrors Watching's 2-show pages. It does not: on a4 the
  two shows land on separate desk pages (only `part:0` binds per page, 2 spines) while phone splits
  differently (4 spines across 3 pages), so the first new box test's group-id assumption failed.

## 3. Decisions, and what decided them

- **Vertical leading:** recompute `line_px` each step from the *stated* `line_px/size_px` ratio and floor
  it at `ceil(size_px)` (plus 1). Rejected leaving leading fixed at 44 (phone box h=320 would overflow
  12-glyph titles: 12*44=528) and rejected keeping the recursive multiply (the bug). Cost to reverse:
  one loop in `flow/measure/block_text.py`; A4 has no step (widest 44 fits w44), so A4 plans are
  byte-identical and the compositions baseline stayed byte-identical.
- **Frame context in page parts:** pass `type_scale=frame.type_scale` in `flow/desk_parts.py::_render`;
  `frame_id` and `compile_effects(frame=frame)` were already frame-correct, `scale` is not a page-part
  concept (parts place in page space). Refuted by a dedicated 40 px phone box test: with the pass the
  phone prints its 36/44 token; dropping the pass prints 40.0/49.0.
- **Proofs:** parameterized the data-only move/disable, second-desk/source, custom section/subsection
  and two-band tests over `("a4","phone")`; added `test_each_frame_reads_its_own_type_cell_and_keeps_the_vertical_leading`
  (wide 40 px phone box vs 74 px a4 box), `test_phone_and_a4_boxes_place_the_spine_in_the_margin_without_overlap`
  and `test_both_refetched_nights_print_non_overlapping_spines_on_a4_and_phone` (both nights, both frames,
  boxes x/y/w/h, `line_px >= size_px`, `h_px == len(lines)*line_px`, native-title oracle).
  `_night_frames` composes both frames once per night and is cached; `_night_data` remains the a4 reader
  in page_compositions (budget 295→273 after moving the shared keying helper out).
- **Tracked baseline writer:** moved `_keyed_pages`, `COMPOSED_DESKS`, `EXCLUDED_ROLES`, `NIGHTS` and the
  night compose into `backend/tests/page_compositions_baseline.py` with `--write`; running it
  reproduced `page_compositions_baseline.json` byte-for-byte (git diff empty) in 36.8 s, closing the
  review's ad-hoc-`/tmp` followup without adding a top-level `scripts/` row (which would owe
  `harness/scripts.toml` and inventory conflicts). The test docstring now names the command; rederive
  lowered the page_compositions budget 295→273 and updated concepts consumers.
- **Render + pixel proof:** obtained node_modules by APFS clone (no npm ci), rendered both refetched
  nights a4 p39/40 and phone p63/64 (n1) / p66/67 (n2) through `scripts/page_png.py` at 100 %
  (794×1123, 390×844); analysed each spine crop's rows by luminance: every glyph cell has ink, zero ink
  rows outside its `line_px` cell, positive blank gaps (min 15/17 rows A4, 7/8 phone). Decks
  updated: `docs/decisions.md` now records the pass2 mechanics and narrows Provisional to the art
  reviewer's judgement of the rendered pages; `docs/style-authoring.md` §7 states the frame cell and
  leading guarantee.
- **Empty-page fix:** `flow/desk_forms.py::_draw` keeps the desk page when a procedure draws
  nothing and drops inserted blank pages; dead `_cap`/`pages_of` deleted so the file stays 619/619;
  corpus test `test_curated_desk_page_content.py`; page hashes 6/6 and baseline writer byte-identical;
  docs decisions/composition-engine updated. Cost to reverse: one block in `_draw`.
- **Trial merge notes:** `git merge-tree --write-tree HEAD land/land-79` clean (448e46ead). Both band
  lanes (b47e3955e, 54ecb585c) conflict ONLY in 4 derived/STATE files (STATE.md, evidence/context-map.json,
  scripts/tests/test_check_sizes_write_tree.py, scripts/tip_stamps.json); size_budgets/concepts auto-merge.
  debloat-batch-b-1-pass3 (09eee24ed) conflicts 8 product files (compose_page.py, composition.py,
  composition_effects.py, continuation.py, desk_forms.py, furniture/cover.py, ground.py, shape_layout.py)
  plus tests/docs/derived. Lander order: land-79 first (clean), band lanes next rederiving the 4 derived
  rows, debloat A before debloat B; when resolving debloat B keep `flow/desk_parts.py` and the
  `with_continuation` tail hook, `effect_ink._fallback_ink` + `composition_effects.compile_effects`
  split, and the `franchise_marks._franchises` move (desk_parts calls `_direction_of`/`_own_pages`
  from desk_forms), then rederive the derived pins and refresh walls.

### 3b. Owner visual-compare addition: the letterhead-only Anime page (live-2026-11-16)

The owner added mid-pass: live-2026-11-16 a4 p27 / phone p51 rendered an empty Anime digest page (3
primitives: THE DAILY TEA, page number, ANIME) attributed to Watching claiming all episodes. Measuring
the measured corpus corrected the premise: on `live-2026-11-16-refetched` (a4 35 pages, phone 66) and
`live-2026-11-16` (a4 37, phone 67) Anime holds **15** items with pictures, and the empty page is the
chosen `page.atelier` plate returning `plate.unavailable` (`_direction_of` finds no art form for
`anime.grid` on that night). `flow/desk_forms.py::_draw` still replaced the desk page with the empty
plate + kept furniture, so a4 lost all 15 Anime items and phone kept 8 on its two continuation pages.
**Fix:** when a procedure draws nothing, `_draw` now keeps the desk's own page and appends the
procedure's reasons (page + findings); an inserted blank page with no non-furniture content is dropped;
a zero-item desk already emits no page (`desk_forms` skips `not desk.item_ids`, confirmed in the corpus
scan). `_draw` gained 10 lines and two dead helpers (`_cap`, `pages_of`, both unused) were deleted, so
`flow/desk_forms.py` stays 619/619 lines (no compression, no ceiling raise). **Proof:**
`backend/tests/test_curated_desk_page_content.py` — red first **8 failed in 45.06 s**, green **8 passed
in 48.07 s** for both live-2026-11-16 nights on a4+phone (no body page is letterhead-only; Anime prints
its items on every Anime page or has no page if the desk holds none). Measured after fix:
`live-2026-11-16-refetched` a4 p27 digest 66 primitives / 15 anime items (was 3 / 0), phone p52 29 / 7
(was 3 / 0); `live-2026-11-16` a4 p29 and phone p53 likewise; page counts unchanged (37/67 and 35/66).
Re-pin: `scripts/page_hashes.py --check` 6/6 (1.2 s); `page_compositions_baseline.py --write` 36/38
pages byte-identical (Anime is a composed desk excluded from that oracle). Docs: `docs/decisions.md`
(new 19 Dec entry, Provisional for art judgement) and `docs/composition-engine.md` §6 step 4.

## 4. Dead ends, with their price

- **Synthetic two-show pagination assumption:** first run of the new box test failed 2 of 20 in 51.20 s
  (`{'desk:shelf.mixed:part:0'} == two groups` on a4; phone 4 spines vs asserted 2). Fix: iterate the
  actual spines by group id and assert title set; not a product bug (~2 min).
- **page_png page numbers:** first phone render asked for pages 66/67 from my direct compose, but
  page_png's `cached_compose` drops the 4 uncached pictures and re-negotiates pages (75-page phone plan,
  spines on 63/64); the PNGs were the right format but wrong pages. Re-rendered from `plan.json`'s page
  numbers; noted the compose-frame/picture availability difference in §8 (~1 min, 52.6 s first run).
- **Dark fixture background:** pixel analysis first counted every row as ink because the dev page
  background is dark (27,33,28) and the spine tone is light; switched to light-luminance ink detection
  (>120) and measured cell confinement accurately (no product change).
- **context-map red** after adding the new module/docs: one `context_map.py --write` (orphan_bytes
  only) and a commit; expected, not a product defect.
- **Guessing the owner's cause:** "Watching claims all episodes leaving Anime zero items" was not the
  measured state (Anime had 15 items; the plate simply could not draw without a form direction). One
  compose+scan (~22 s) settled it instead of changing claims.
- **Masked exit code:** a `pytest ... | tail` run was killed at its 420 s alarm on the known-heavy
  `test_curated_desk_flow.py::test_a_captured_days_desks_print_in_order_and_every_item_once[a4]` and the
  pipe returned 0. Reran to a log file with `rc=$?` and excluded the three `captured_days` nodes
  (pre-existing heavy/red on base): 35 passed, 3 deselected in 376.57 s.

## 5. What I could not find

- Nothing in the product was missing. Two honest gaps remain: (1) `verify-changed --plan` selects 245
  test files (backend+scripts curated contracts) and was NOT run whole — owning/focused files (7 test
  files, 100 nodes) ran directly instead; (2) the rendered review is programme-measured (PNG pixel
  analysis), not a human art judgement beside the previous design, so `docs/decisions.md` stays
  Provisional only for that judgement. The page_png runs report missing external pictures unrelated to
  the text spines (n1 phone p66 4/11 broken, n2 a4 p41 1/6, n2 phone p68 1/4, uncached cache entries).

## 6. Where I waited

- Focused owning group: 100 passed in 417.48 s; the shared machine was running another lane's full
  `pytest_counts` suite concurrently (load made a 6-file set that took 49 s in isolation take ~7 min).
- Both-frame compose of one refetched night: 20.8 s (12-01) and 23.4 s (11-30).
- page_png first compose per night 52.6 s / 52.2 s, then cache hits 3.6–3.9 s per frame pair.
- Walls refresh: parameter-proofs 45.8 s, scenarios 6.1 s (measured 47.2/6.7 s last time); rederive 36.8 s
  for the new writer's two-night compose.

## 7. What I would delete, and what I would keep

Delete the ad-hoc `/tmp` baseline rewrite habit (now a tracked writer); keep the 40 px wide-box token
proof and the both-nights rendered pixel check — they are the two signals that would have caught the
pass1 blocker before a reviewer did. Also keep `_night_frames`'s single both-frame compose: running a4
alone per reader paid twice for one paper (the pass1 page cost).

## 8. What I would tell the next lane, in three lines

1. Run `TDTOBS_TEST_TIMEOUT_SECONDS=0 uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_page_parts.py`
   first (~49 s, 20 passed); the phone invariant is `line_px >= size_px` on every vertical primitive,
   and the 40 px box test is the one that catches a missing `frame.type_scale`.
2. `frontend/node_modules` is not carried by `git coworktree add` when the source worktree lacks it;
   clone it APFS (`cp -cR`) from a sibling worktree with the same `package-lock.json` sha (1.6 s) rather
   than `npm ci`; `page_png.py` then renders with the already-cached chromium.
3. `page_png.py`'s `cached_compose` plan can have different page numbers from a direct
   `compose_plans` call (missing picture cache changes pagination): read `<out>/plan.json` for the
   pages you ask for. The tracked compositions writer is
   `uv run python backend/tests/page_compositions_baseline.py --write` (byte-identical on this tree).

## 9. Honest numbers

- Blocker reproduced (evidenced, compose 20.8 s): phone `desk:watching:part:0` 22.0/11.0 w22 h121,
  part:1 h132 on pages 66/67; a4 part:0 44.0/54.0 w44 h594, part:1 h648.
- After fix, both refetched nights (evidenced, compose 20.8 s + 23.4 s): a4 44.0/54.0 w44 h594/648
  (unchanged); phone 22.0/27.0 w22 h297 and 21.5/26.0 w22 h312; 0 primitives with line_px < size_px.
- Rendered 100 % PNGs (evidenced, 8 pages): A4 794×1123, phone 390×844; ink cells = glyph count
  (11/11, 12/12), ink rows outside cells 0, min blank gap 15/17 rows A4 and 7/8 rows phone on both nights.
- Mutations (evidenced): drop `type_scale` → phone 40.0/49.0 ≠ 36.0/44.0, 1 failed 1 passed 0.34 s;
  restore old leading loop → 3 failed 3 passed 43.23 s (phone 22.0/16.0 < 22.0); both restored
  byte-identical (md5 checked).
- Tests (evidenced): page_parts 20 passed 48.68 s; focused 7 files 100 passed 417.48 s (page_parts,
  page_compositions, numeral_ink, page_hashes, watching_aired, desk_truth, every_item_once).
- Checks (evidenced): verify-static-changed BASE=46893505f green for 5 python files (5 formatted, pyrefly
  0 errors, vulture 0 new, sizes 5 changed 0 over, comments 0 unmarked); static_delta PASS 0/0/0; seam
  gate passed 2 curated checks; rederive every pin matches (size budget 295→273 lower-only); walls
  0/4 stale (parameter-proofs 45.8 s green, scenarios 6.1 s green); context_map green; log-lint 0 red;
  tip-audit 97/98 (only lander suite receipt stale); check_sizes whole tree 0 over budget (30
  pre-existing over ceiling; none of this lane's changed files); check_comments whole tree counts below
  pins; verify-changed plan 245 files not run (honest gap, owning files run directly).
- Empty Anime page (evidenced): red 8 failed 45.06 s -> green 8 passed 48.07 s; before a4 p27 3
  primitives / 0 items, phone p52 3 / 0; after a4 p27 66 / 15, phone p52 29 / 7; page counts live
  37/67 and refetched 35/66 unchanged; page_hashes 6/6; baseline writer byte-identical.
- Related tests (evidenced): 40 passed 7.12 s (desk_forms, refusals, compose_plans, shape_layout);
  35 passed 376.57 s (anime_look, screen_print, page_prints_only, desk_flow minus 3 captured_days);
  35 passed 179.09 s (page_parts 20 + page_compositions 7 + desk_page_content 8).
- Final-tree re-render (evidenced): page_png recomposed both nights at fad548ea7 (50.4 s + 50.3 s,
  then cache hits 3.6/3.7 s); n1 a4+phone and n2 phone plan.json are byte-identical to the earlier
  render, n2 a4 pages/primitives are identical and only plan findings differ (route.selected 2->1,
  judge_comparison removed; desk_forms runs after route selection and its pages are unchanged).
  Pixel analysis on the final PNGs gives the same cell/gap numbers (A4 44/54, phone 22/27 and 21.5/26;
  ink cells 11/11 and 12/12; 0 rows outside; min gaps 15/17 and 7/8).
- No rendered pages were edited or committed (PNGs live in /tmp); no secrets or content logged.

## 10. Tools I did not use, and why

- `make find` — not_needed; the brief named the files and exact repro command.
- `make explain` — not_used; assertions and static output named their own lines.
- `make cost` — not_used; timings came directly from pytest/page_png/rederive.
- `make verdict` — not_run; no merge or land requested.
- `make lanes` — not_used; one isolated worktree, no shared-file claims.

## 11. Be ambitious and reframe

**Goal beyond the goal — Altitude, Depth, Range.** Altitude: the outcome is not "make the phone spine
stop overlapping" but "a page part obeys the frame it is rendered in, and no vertical glyph cell can
ever be shorter than its glyph no matter what a style row states" — the invariant now holds for every
vertical primitive (A4, phone, kiosk-style boxes) and the page-part context carries the frame's type
scale for any future part. Depth: measured the actual plan primitives and then went one level below
the plan to the reader's own pixels (100 % PNGs from the real SvelteKit reader; row-scanned each crop
for cell confinement and gaps), and made both root causes independently falsifiable by mutation runs
rather than trusting one green compose. Range: borrowed the renderer's cell model (`Text.svelte` stacks
at `line_px`) to derive the `line_px >= size_px` law, used the platform's APFS clone to restore the
deleted `node_modules` in 1.6 s (no install), and closed the baseline-maintenance gap with a tracked
writer that reproduces the tracked JSON byte-for-byte. Beyond the literal brief: parameterized the
existing generic/second-desk/custom-section proofs across both frames, and corrected the pass1 worklog
metadata (tip 46893505f, 27 files, 13 Python files) and its overclaimed phone sentence.

**Reframe — problem shape and term.** Pass1 chose the right shape — a **style-owned page part** vs. a
Watching special-case — but its phone claim was a **frame-context assumption vs. per-frame truth**: the
mechanism was conceptually extensible yet silently typeset with A4's cell because the frame's type
scale never entered the part's context, and a stateful rounding step turned "shrink to fit" into a
0.5-ratio collapse. The distinguishing sign of the fix is not prose: it is that the rendered phone
pixels now show one glyph per `line_px` cell with positive gaps (0 ink rows outside cells) on both
refetched nights, and that dropping either the frame context or the ratio-preserving step reddens a
named test. Scope stays owner decision A; no product contract or desk name changed. The owner's mid-pass
visual finding added one more shape: **an empty form vs. a desk's own page** — a refused procedure
(`plate.unavailable`) must not erase the page it was chosen for; the outcome is measured on the live
night (a4 p27 now carries 66 primitives / 15 Anime items, phone p52 29 / 7) and red-first
`test_curated_desk_page_content.py` keeps the invariant "no body page is letterhead-only".
