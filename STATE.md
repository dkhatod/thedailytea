# STATE — lane/base-reds-curated-2

## Done
- Reproduced both base-reds at floor `8b4a44baa` in `/tmp/wt-brc2` (corpus present):
  stories live-day 15.86 s pytest / 23 s wall; desk flow [a4] 57.79 s / 64 s; [phone] 78.89 s / 86 s.
- Stories red: stale expectation vs owner D59 (1 Dec; reading page owns only its article; ALSO members go to
  More). 969edc8e7 removed the only product also_items call; 981fb02c1 updated a sibling only. Rewrote the
  live-day test to D59 (members print once in More with ledger keys, no repeat/no undeclared/overset ALSO);
  moved fixture helpers to tests/curated_stories_phase2_fixtures.py to keep the size budget.
- Desk flow red: real product/critic defects fixed at root:
  - critic/printed_policy.py owns printed()/edition_pool/edition_candidates; printed() counts real feature
    groups (not cover furniture/empty groups), page.rids, preview cells, From More bands, rows/pairing/also;
    More candidates allowed for foreign; once rule split to membership_once.py.
  - editor/desk_plan.py keeps selector-mode pricing for desk features (removed stale notice demotion), so
    extent matches printed reads; desk room exact extent re-pinned to 9.25 with D149 why-marker.
  - flow/deskflow.py excludes printed read features from row ids and appends leftover ids as rows for all
    formats; form_compose.py resets PageFiller via route_item_pages.fresh_sections; page_end.py band excludes
    already-printed pages (band_pool.py); section_exhibits guard moved to exhibit_guard.py; more_entries.py
    holds committed ALSO members first (more_held.py); breather/opener keep desk_id (breather_sections.py);
    route_item_pages.py states batch item ids and replace_desk_pages keeps unrepresented desk items.
  - Helpers split to new modules to keep size budgets: 0 over budget, 0 over ceiling.
- Final proofs on final code (commit 395929e15):
  - stories live-day: 1 passed in 11.03 s (wall 18 s).
  - desk flow [a4]: 1 passed in 81.26 s (wall 88 s).
  - desk flow [phone]: 1 passed in 98.29 s (wall 105 s).
  - desk sitting [a4]+[phone]: 2 passed in 417.17 s (wall 426 s) on rebuilt plans.
  - critic membership+rundown 35 passed; More/cover/pairing/desk forms 42 passed; opener fast 21 passed;
    desk room 7 passed (after re-pin); book+compose_plans 36 passed; fast batch 59 passed 0 failed;
    ruff check/format clean; import contracts green; check-sizes-changed 0 over; verify-static-changed green;
    static_delta PASS; seam check exit 0 (curated); log-lint green; rederive green.
  - Cold real_day_plans rebuild after desk_plan change: 123.9 s CPU / 127.9 s wall (30 plans; fixture setup
    excluded via pytest timeout_func_only=true).

## Next command
- Run final rederive/tip_stamps + context_map LAST commits, then verify-static-changed / check-sizes /
  static-delta / seam / log-lint / tip-audit at the final sha; copy worklog to source evidence; report.

## Notes
- Loaded-machine phone run timed out at 305 s wall (121 s user CPU, load avg ~143), then passed alone at
  load ~44 and again at 98.29 s; no deadline was changed.
- No page hashes/variety pins touched.
