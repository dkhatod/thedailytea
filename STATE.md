# STATE — lane/curated-watching-anime-pictures-1

- Base lane/watching-native-title-1-pass2 @ 16b2cecfc in /tmp/wt-wap1; resumed from b6a1b8502 after network
  EPIPE; corpus present; skip OptMem.
- Product fixes at b6a1b8502: Watching `card_when` (facts.kind eq episode) + usable portrait still ->
  `card_grid` template (Band CELL/CELL, watch-grid-cell 260-306); phone `Template.keeps_stills` holds card
  stills. Anime measured `plan.form_direction`: `page.atelier` needs direction true, `page.covers` wall
  (direction false) prints 15 covers on undirected live nights; refetched nights keep atelier.
- Resume commit 4f0dfc94d (then 070354176 concepts/pins, 3d3943a7d wall stamps, 105e3754b context map):
  split six over-budget modules into measured_paths, format_rows, desk_direction, desk_offers, cell_parts,
  watch_cards (sizes 0 over budget); test lint/typing fixed; Astra-2 finding 1 fixed in desk_forms._draw
  (composed page folio redrawn from desk.name: a4 p31/32 YOUTUBE; anime/watching/youtube pages
  ANIME/WATCHING/YOUTUBE on a4+phone); finding 2 determined on preview b3e8f25b0 (/tmp/wt-prevb): phone
  p53-55 Anime digest + From More·5 repeated 5 exact AniList titles across 10 distinct IDs (same
  source_id/URL/series_id, different version_id; never dedup by title); our branch wall p53 has 15 claimed
  covers and no From More; test requires same-title distinct items on one page to print different visible
  words and episodes to show an episode marker.
- Measurements live-2026-11-16 a4: Watching p30 2 items/2 pics slack 318 (was 727/849); Anime p29 15 pics/15
  items slack 234; YouTube p31/32 folio YOUTUBE. phone: Anime p53 15 pics/15 items slack 68; Watching
  p54/55 1 pic each slack 162/193; pages a4 36 (was 37), phone 65 (was 67).
- Tests: new file 18 passed 74.65 s; owning batch 113 passed 575.06 s, 1 deselected (corpus-wide spine
  band-hole test; >8 min heavy, honest gap); folio red first 4 failed 51.71 s; prior mutations 2/2 red.
- Pins: page_hashes 6/6; baseline 36/38 pages byte-identical; render live a4 29-32 + phone 53-57 pictures
  15/15,2/2,6/6,8/8 and 15/15,1/1,1/1,4/4,8/8 drawn, 0 broken.
- Checks: verify-static-changed BASE=16b2cecfc green; static_delta PASS 0 new; seam passed (2 curated
  checks); check_sizes whole tree 0 over budget (30 pre-existing over ceiling debt); comments whole tree
  below pins; log-lint 0 red; context_map green after write; tip_audit 97/98 (only lander suite_green stale),
  0/4 walls stale (parameter-proofs + scenarios signed at 070354176).
- Merge conflicts (git merge-tree): land/land-79 conflicts only STATE.md, docs/concepts.md,
  evidence/context-map.json, scripts/concepts.json, scripts/tests/test_check_sizes_write_tree.py,
  scripts/tip_stamps.json (derived/STATE); lane/curated-band-gap-fill-1-pass3 additionally conflicts
  backend/tests/page_compositions_baseline.json, backend/tests/test_curated_page_compositions.py,
  scripts/size_budgets.json, scripts/scripts_inventory.json; watching-native-title-1-pass2 is ancestor (clean).
- No merge/push.
