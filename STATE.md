# STATE — lane/base-reds-curated-2

## Done
- Reproduced both base-reds at floor 8b4a44baa in /tmp/wt-brc2 (corpus present): stories live-day 15.86 s pytest/23 s wall; desk flow [a4] 57.79 s/64 s, [phone] 78.89 s/86 s.
- Stories: root = stale test vs owner D59 (1 Dec; reading page owns only its article; ALSO members go to More; 969edc8e7 removed the also_items call, 981fb02c1 updated a sibling only). Rewrote live-day test to D59: each declared member prints once on a More page with a ledger key, no OVERset ALSO lines, no undeclared member, no repeated story. Adapted the once-ALSO fixture to clear the member rid with its primitives.
- Desk flow: real product/critic defects, fixed at root:
  1. critic/reading.py printed(): aligned with flow/printed.py PrintedIds.of_pages (preview cells, From More band, page.rids, real page-form groups); air: excerpt is furniture; ROW_GROUPS canonical to rundown; cut-continuation More rids skipped; edition_candidates() allows More pool for foreign.
  2. flow/deskflow.py: read features excluded from the row ids (no features+rundown twice); leftovers after page forms append as rows for every format (not only prints_all).
  3. flow/form_compose.py: RecipePass re-poured built sections with a spent PageFiller; clone fillers before the recipe pour.
  4. flow/compose_page.py: PageFiller._close falls back to a reserved still as a text row instead of dropping it.
  5. flow/page_end.py: From More band excludes items already printed on More/pages (PrintedIds.of_pages).
  6. flow/section_exhibits.py: exhibit skipped when a desk page form already drew a suite item.
  7. flow/more_entries.py: committed ALSO members held before the optional ledger remainder on More.
  8. flow/furniture/breather.py: breather/opener sections keep their desk_id.
  9. flow/composition.py: route pages state batch item ids (feats/rids) and _replaced keeps unrepresented desk items instead of dropping whole desk pages.
- Verified so far: stories live-day passed 17.28 s (wall 28 s); critic membership+rundown 35 passed (0.27 s); More/cover pairing/pairing returns/desk forms 42 passed (13 s); probes show once clean on fullstory, heavy, live-11-16 a4, live-11-28 missing 0.

## Next command
- Run probe27b for room-wire once; then targeted deck [a4]/[phone], whole stories phase2 and desk flow files, related route/form tests.
- Update worklog/STATE, run sizes/static delta/seam/rederive/context-map LAST, commit, report final sha.

## Open question / notes
- Keep check_sizes/static green; run ruff format on all changed files; don't weaken tests.

## Last thing that worked
- stories live-day 1 passed in 17.28 s (wall 28 s); live-2026-11-28-desks a4 once missing 0 after composition route fixes.
