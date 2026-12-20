# STATE — lane/curated-watching-anime-pictures-1

- Base lane/watching-native-title-1-pass2 @ 16b2cecfc in /tmp/wt-wap1; resumed from b6a1b8502 after network
  EPIPE; corpus present; skip OptMem.
- Product fixes committed at b6a1b8502: Watching watch_grid matches style `card_when` (facts.kind eq
  episode) + usable portrait still -> `card_grid` template (Band CELL/CELL, watch-grid-cell 260-306); phone
  `Template.keeps_stills` holds a card still open. Anime: measured `plan.form_direction`;
  `page.atelier` needs direction true, `page.covers` wall (direction false) prints 15 covers on undirected
  live nights; refetched nights keep atelier.
- Resume fixes on top (uncommitted before this commit): split six over-budget modules into new modules
  (measured_paths, format_rows, desk_direction, desk_offers, cell_parts, watch_cards) so check_sizes --changed
  is 0 over budget; test lint/typing fixed; Astra-2 finding 1 fixed in desk_forms._draw (composition page
  redraws folio from desk.name: a4 p31/32 folio YOUTUBE, phone desks likewise); finding 2 investigated on
  preview b3e8f25b0 (/tmp/wt-prevb): p53-55 Anime digest + From More·5 prints 5 unclaimed AniList copies
  (same source_id/URL/series_id, distinct version_id) repeating 5 exact titles across 10 IDs; our wall page
  p53 prints 15 claimed covers, no From More, and repeated-title/episode tests assert visible distinction.
- Measured live-2026-11-16 a4: Watching p30 2 items/2 pics slack 318 (was 727/849); Anime p29 15 pics/15
  items slack 234; YouTube p31/32 folio YOUTUBE. phone: Anime p53 15 pics/15 items slack 68; Watching p54/55
  1 pic each slack 162/193; pages a4 36 (was 37), phone 65 (was 67).
- New test backend/tests/test_curated_watch_anime_pictures.py: 18 passed 74.65 s (10 original + 4 folio owner
  + 4 repeated-title/episode). Red first: folio 4 failed 51.71 s; prior mutations card_still False and old
  sparse anime path red.
- Pins: page_hashes 6/6; page_compositions_baseline --write 36/38 pages byte-identical; render live a4
  29-32 + phone 53-57 pictures 15/15,2/2,6/6,8/8 and 15/15,1/1,1/1,4/4,8/8 drawn, 0 broken.
- Docs: docs/decisions.md (card grid, covers fallback, folio owner, preview duplicate note);
  docs/style-authoring.md (card_when, plan.form_direction); worklog log-lint green.
- Next: commit product/docs/worklog; rederive report/stamps; make walls-refresh; commit wall stamps; final
  tip-audit (expect only lander suite receipt stale), verify-static-changed/delta, seam, context_map.
- No merge/push.
