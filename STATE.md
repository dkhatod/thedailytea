# STATE — lane/curated-watching-anime-pictures-1

- Base lane/watching-native-title-1-pass2 @ 16b2cecfc in /tmp/wt-wap1; corpus present; skip OptMem.
- Product fixes on tree (committed): Watching watch_grid matches style format `card_when` (facts.kind
  eq episode) and a usable portrait still -> new `card_grid` template (Band CELL/CELL, watch-grid-cell
  picture 260-306) instead of Screening Room slate; phone keeps card stills open (PageFiller._close
  skips `Template.keeps_stills` items). Anime: new measured path `plan.form_direction`; page.atelier
  needs direction true, new page.covers wall (direction false, covers wall spec) prints 15 pictures
  on undirected live nights; refetched nights keep atelier.
- Measured live-2026-11-16 a4: Watching p30 2 items/2 pics slack 318 (was p30/p31 1 item each,
  0 pics, slack 727/849); Anime p29 15 pics/15 items slack 234 (was 66 prims 0 pics); a4 36 pages
  (was 37), phone 65 (was 67). live-refetched: a4 34/phone 64, Watching 2 pics, Anime 15 pics.
  day-12-01-refetched unchanged 45/79, atelier p31 still 5 pics.
- New test backend/tests/test_curated_watch_anime_pictures.py: 10 passed 69.36 s (red mutations:
  card_still False -> 0 pictures for 2 items; old sparse anime path -> 12/15 covers missing).
- Existing green so far: desk_page_content + watch_program + watching_aired + anime_route + anime_look
  + page_parts 66 passed except watch_program portrait fixed by card_when (watch_program 7 passed).
- Next: run page_hashes --check, baseline writer --write, spine/template/desk_truth/anime tests,
  render page_png live-2026-11-16 a4+phone --fetch-pictures, then docs/context/walls/rederive/checks.
- Docs: docs/decisions.md (two 20 Dec entries), docs/style-authoring.md (card_when, plan.form_direction).
- Re-pins: check both writers on this tree (expect byte-identical; live nights not pinned).
- Next command: uv run python scripts/page_hashes.py; then writer checks; no merge/push.
