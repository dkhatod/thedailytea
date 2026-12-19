# base-reds-curated-2 — curated base-reds: D59 live-day ALSO test and desk-flow once

## 1. Where I started, and why there
- Lane base floor `8b4a44baa` in `/tmp/wt-brc2` (repo-context worktree with `harness-local/corpus/real`, 14 days present).
- Reproduced first: `test_curated_stories_phase2.py::test_the_live_day_prints_member_lines_with_keys_and_no_repeat` (15.86 s pytest / 23 s wall warm cache) failed `live-2026-11-16-desks/a4 printed no ALSO lines`; `test_curated_desk_flow.py::test_a_captured_days_desks_print_in_order_and_every_item_once[a4]` (57.79 s / 64 s) and `[phone]` (78.89 s / 86 s) failed `once.missing/once.foreign/once.twice`. `test_each_captured_days_reader_gets_its_own_copy` passes (18.86 s / 25 s) and is not parametrized.

## 2. Recon that paid, and what did not
- Paid: `docs/archive/curated-edition-design-decisions-2026-11.md` (D59 line 316), `docs/art-direction.md`, `flow/returned.py`, `git log -S also_items` -> `969edc8e7` removed the only product `also_items` call; `981fb02c1` updated a sibling test to D59, not the live-day test. So stories red is a stale expectation against D59, not a missing ALSO product feature.
- Paid: `docs/composition-engine-gaps.md` GAP-01/GAP-71 named the desk-flow once debt; probes showed `compose` and `compose_plans` produce identical once rows (not a judge/variants difference).
- Paid: comparing `critic/reading.py::printed()` with `flow/printed.py::PrintedIds.of_pages` found preview cells, From More bands, page rids and page forms uncounted; `more_entries._pool` vs `edition_pool` explained foreign More rows; tracing `paging.place`/stack showed `form_compose.compose_recipe` re-poured spent PageFiller objects; `_replaced` dropped whole desk pages including unrepresented shapes (anime.route), and `composition._draw_desk` route bands carried no item ids.
- Paid: the desk-flow sitting neighbour (`test_a_desk_paper_does_not_print_more_than_its_sitting`) exposed a stale desk ledger pricing: `editor/desk_plan.py` demoted every non-feature desk feature to `notice`, so a briefing's full reads were priced as rows (extent read 5.75 vs legacy 22.5). Removing the demotion prices features by selector mode; live-28 a4 extent 21.0/22.0 and over_sitting now 0 was 0.
- Did not pay: reading gaps docs as contract (they are historical); assuming `make verify-fast` could be run in lane (not run; scoped owning files instead).

## 3. Dead ends and their price
- `PageFiller._close` light-page fallback: suspected cause of dropped desk items; adding a fallback did not change missing counts, and the real cause was RecipePass re-pouring spent fillers. Reverted compose_page.py to floor (0 lines vs floor).
- Adding `rundown_more` item ids to `edition_pool`: live required count exploded 80 -> 322 and reported 261 missing because the remainder is optional More pool, not a committed print; replaced with `edition_candidates` allowed for `once.foreign` only.

## 4. What I could not find
- No ADR/decision requiring ALSO lines restored on reading pages; D59 is explicit that they go to More. No corpus edit was made (corpus untouched).

## 5. Where I waited / bounded work
- Rebuilding `review.real_day_plans()` (30 plans) after the desk pricing fix took 123.9 s CPU / 127.9 s wall cold; the corpus tests' module fixture pays this once and the timeout guard excludes fixture setup (`timeout_func_only = true`).
- Full `make verify-changed` (623 files / ~48 min) was not run (memory/time, brief allows owning files directly). The slow corpus test `test_no_also_prints_above_its_own_principal_body_on_any_corpus_plan` composes every real day both frames (measured >180 s in a bounded attempt, killed); `test_curated_opener.py::test_no_desk_page_prints_ink_past_the_content_foot` likewise composes every desk day (bounded batch stopped after >60 s).

## 6. The one deletion I believe in
- The dead product call to `also_items` from D59 stands (no restore); the stale live-day "must print ALSO lines" assertion was replaced by the D59 contract (members print once in More with ledger keys, no repeat).

## 7. Three lines for the next lane
- D59 owns reading pages: members go to More; More now holds committed ALSO members before optional remainder (`more_held.py`).
- `PageFiller` is stateful and must be cloned per pour (`route_item_pages.fresh_sections` in `compose_recipe`); never re-pour spent fillers.
- Route composition replaces only represented items (`replace_desk_pages`); batched route bands state their batch item ids on the page; desk_id survives breather/opener sections; `printed()` lives in `critic/printed_policy.py` and counts only real feature groups; desk features keep selector-mode pricing in `editor/desk_plan.py` (D149), with the desk-room exact extent re-pinned to 9.25.

## 8. Tests and proofs (evidenced)
- Reproduced base reds before changes: stories 15.86 s pytest / 23 s wall; desk [a4] 57.79 s / 64 s; [phone] 78.89 s / 86 s (warm cache).
- After fixes: stories live-day 21.55 s / 32 s wall before split and 11.03 s / 18 s on the final code; desk flow [a4] 82.96 s / 91 s and [phone] 190.43 s / 202 s on old-plan cache with default 300 s deadline (user 167.9 s; one run under load avg ~143 timed out at 305 s wall with 121 s user CPU, then passed alone at load ~44 — same code, no deadline change). After the desk pricing fix rebuilt plans (123.9 s CPU / 127.9 s wall cold): final code runs [a4] 81.26 s pytest / 88 s wall and [phone] 98.29 s / 105 s wall; live-28 a4 over_sitting now 0 was 0.
- Related owning tests: critic membership+rundown 35 passed (0.27 s); More/cover pairing/pairing returns/desk forms 42 passed (13.0 s); opener unit tests 21 passed (0.45 s) with the two all-corpus slow tests deselected; desk room/editor/truth 18 passed after re-pinning the stale exact extent (9.25, D149 reads keep selector pricing); book + compose_plans 36 passed (4.13 s) after narrowing printed() to real feature groups (cover furniture no longer counts as a feature print); sitting [a4]+[phone] 2 passed (417.17 s / 426 s wall); ruff check/format clean; import contracts green; check-sizes-changed 0 over budget / 0 over ceiling; log-lint green; probes: fullstory/heavy/live-11-16/live-11-28/room-wire once rows empty.

## 9. Estimates
- `evidenced`: D59 is the contract for stories; desk-flow once rows were real product/critic defects across 4 mechanisms (printed authority, recipe filler state, route page replacement/batch ids, desk leftovers/read ids).
- `unevidenced`: whether CI without corpus skips both files (requires corpus gate); long-term style effects of membership split.

## 10. Tools I did not use, and why

- `make find`: `not_used` — brief named every owning file; read them directly.
- `make explain`: `not_used` — gates were read from Makefile/HEAD; no explain lookup needed.
- `make cost`: `not_used` — bounded owning tests were run directly and timed.
- `make verdict`: `not_used` — no merge/landing; base reds were reproduced at floor.
- `make lanes`: `not_used` — all edits are in this lane's own worktree.

## LOG
```jsonl
{"t": "2026-12-19T04:16:38Z", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-19T04:16:38Z", "stamp": "observed", "cmd": "uv run pytest backend/tests/test_curated_stories_phase2.py::test_the_live_day_prints_member_lines_with_keys_and_no_repeat", "exit": 1, "why": "base red: printed no ALSO lines, warm 15.86s"}
{"t": "2026-12-19T04:16:38Z", "stamp": "observed", "cmd": "uv run pytest backend/tests/test_curated_desk_flow.py::test_a_captured_days_desks_print_in_order_and_every_item_once[a4]", "exit": 1, "why": "base red: once.missing 57.79s"}
{"t": "2026-12-19T04:16:38Z", "stamp": "observed", "cmd": "uv run pytest backend/tests/test_curated_desk_flow.py::test_a_captured_days_desks_print_in_order_and_every_item_once[phone]", "exit": 1, "why": "base red: once.missing 78.89s"}
```
