# STATE — lane/base-reds-curated-2-pass2

## Base
- Branch `lane/base-reds-curated-2-pass2` on `lane/base-reds-curated-2` @ `e5d41507daea7909f91cd8e7865f964d8de564a0`
  (integration base `1084f1eaa`; pass-1 floor `8b4a44baa`). Worktree `/tmp/wt-brc2p2`, corpus present.

## Done
- Blocker reproduced: `uv run pytest -q -p no:randomly backend/tests/test_curated_more_title_handles.py`
  => 1 failed in 0.88 s (`assert handles` `[]`).
- Root cause (two facts, both measured):
  1. Pass-1 `form_compose.compose_recipe` resets every `PageFiller` (`fresh_sections`) so the
     recipe body prints the desk pages the main pour consumed. That is needed: without it
     `live-2026-11-16-desks` reds `once.missing` (31 items) and `_busy_plan` once.missing 14.
  2. With the desk pages printed, `_busy_plan` (42 items, all news briefing) prints all 42:
     the editor seats 36 full features, `reading_front` opens 6 reads and demotes 30 to briefs,
     and the flow prints all 30 briefs on two briefing pages (91 + 45 primitives) although the
     briefing stop (`BRIEFS_PER_DESK` = 10, ADR-0100; `capped_briefs` in the editor) only
     counted non-feature rundown rows. The fixture was an "overflowing day" only while the
     recipe dropped desk pages; the briefing stop was the missing rule.
- Fix (data/ownership unchanged, no test touched):
  - `contracts/reads.py`: one home for `read_allowance` and `choose_reads` (D150/D151), used by
    both `flow/reading_front.py` and the editor, so the plan commits the reads the flow prints.
  - `editor/brief_stop.py`: moved `capped_briefs` out of `desk_plan.py`, added
    `seat_briefing_features` (trims a briefing desk's features to reads + brief stop; the
    dropped stories return to the pool and `capped_briefs` reserves their brief slots; they are
    never pairing partners) and `briefing_caps`.
  - `editor/desk_plan.py`: computes cuts before seating, calls `seat_briefing_features`, passes
    `reserved` to `capped_briefs`, excludes dropped stories from pairing candidates, 637 lines
    (budget 658).
- `_busy_plan` after the fix: 12 pages; briefing p9 = 6 reads + 10 briefs; More p10 prints 20
  candidates (16 `more:desk:` title handles); `once` 0 rows; desk reason `brief_cap cap=10`;
  ledger `desk.news.left` 20, destination More.
- Followups: size_budgets entries recorded for `contracts/reads.py` 70, `critic/printed_policy.py`
  173, `editor/brief_stop.py` 143, `flow/more_held.py` 72, `flow/route_item_pages.py` 173 (no
  raises; reads/brief_stop lowered after format); dated D149 record appended to `docs/decisions.md`
  quoting the only tracked carriers (the engine comments) so the `test_curated_desk_room` 9.25
  re-pin is checkable.
- Final tree: clean; rederive byte-identical (0 walls to re-read after the last pin); tip-audit --require-tip 91/92 (1 red = suite receipt, the lander's); context-map green (written last). The report carries the final sha.
- Checks: verify-static-changed BASE=e5d41507d green (4 python files, ruff/format/pyrefly 0,
  imports, comments 0 added, docs sweeps, context-map after --write); check_sizes --changed 0 over
  (desk_plan 637/658, reads 70, brief_stop 143); seam gate passed (api, curated, plugins, schema);
  static_delta --base e5d41507d PASS (0 introduced, 11 pre-existing; vs 1084f1eaa the same 11
  files are lane-base files not this diff); log-lint green; verify-changed BASE=e5d41507d static
  green 12 s, suite NOT MEASURED (260 of 879 files selected, memguard cap 4000 MB, peak 4006 MB,
  killed at 331 s); owning tests run directly instead.

## Next command
- Run static/seam/sizes/static_delta/log-lint/tip-audit, context_map --write last, rederive, commit.

## Notes
- Pre-existing reds on the lane tip (reproduced with changes stashed): 7 in
  `test_curated_edition_shape.py` (band tests) and 1 in `test_curated_desk_character.py`
  (anime wall); the two pairing reading-page reds named in the review are pre-existing too.
- No page hashes/variety pins touched. The vacuous ledger-key clause review followup (More
  primitives carry 0 numbers) is not in this brief's bounded list; noted, not changed.
