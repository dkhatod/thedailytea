# base-reds-curated-2 — curated base-reds: D59 live-day ALSO test and desk-flow once

## 1. Where I started, and why there
- Lane base floor `8b4a44baa` in `/tmp/wt-brc2` (repo-context worktree with `harness-local/corpus/real`, 14 days present).
- Reproduced first: `test_curated_stories_phase2.py::test_the_live_day_prints_member_lines_with_keys_and_no_repeat` (15.86 s pytest / 23 s wall warm cache) failed `live-2026-11-16-desks/a4 printed no ALSO lines`; `test_curated_desk_flow.py::test_a_captured_days_desks_print_in_order_and_every_item_once[a4]` (57.79 s / 64 s) and `[phone]` (78.89 s / 86 s) failed `once.missing/once.foreign/once.twice`. `test_each_captured_days_reader_gets_its_own_copy` passes (18.86 s / 25 s) and is not parametrized.

## 2. Recon that paid, and what did not
- Paid: `docs/archive/curated-edition-design-decisions-2026-11.md` (D59 line 316), `docs/art-direction.md`, `flow/returned.py`, `git log -S also_items` -> `969edc8e7` removed the only product `also_items` call; `981fb02c1` updated a sibling test to D59, not the live-day test. So stories red is a stale expectation against D59, not a missing ALSO product feature.
- Paid: `docs/composition-engine-gaps.md` GAP-01/GAP-71 named the desk-flow once debt; probes showed `compose` and `compose_plans` produce identical once rows (not a judge/variants difference).
- Paid: comparing `critic/reading.py::printed()` with `flow/printed.py::PrintedIds.of_pages` found preview cells, From More bands, page rids and page forms uncounted; `more_entries._pool` vs `edition_pool` explained foreign More rows; tracing `paging.place`/stack showed `form_compose.compose_recipe` re-poured spent PageFiller objects; `_replaced` dropped whole desk pages including unrepresented shapes (anime.route), and `composition._draw_desk` route bands carried no item ids.
- Did not pay: reading gaps docs as contract (they are historical); assuming `make verify-fast` could be run in lane (not run; scoped owning files instead).

## 3. Dead ends and their price
- `PageFiller._close` light-page fallback: suspected cause of dropped desk items; adding a fallback did not change missing counts, and the real cause was RecipePass re-pouring spent fillers. Reverted compose_page.py to floor (0 lines vs floor).
- Adding `rundown_more` item ids to `edition_pool`: live required count exploded 80 -> 322 and reported 261 missing because the remainder is optional More pool, not a committed print; replaced with `edition_candidates` allowed for `once.foreign` only.

## 4. What I could not find
- No ADR/decision requiring ALSO lines restored on reading pages; D59 is explicit that they go to More. No corpus edit was made (corpus untouched).

## 5. Where I waited / bounded work
- Full `make verify-changed` (623 files / ~48 min) was not run (memory/time, brief allows owning files directly). The slow corpus test `test_no_also_prints_above_its_own_principal_body_on_any_corpus_plan` composes every real day both frames; record wall time if run bounded.

## 6. The one deletion I believe in
- The dead product call to `also_items` from D59 stands (no restore); the stale live-day "must print ALSO lines" assertion was replaced by the D59 contract (members print once in More with ledger keys, no repeat).

## 7. Three lines for the next lane
- D59 owns reading pages: members go to More; More now holds committed ALSO members before optional remainder (`more_held.py`).
- `PageFiller` is stateful and must be cloned per pour (`route_item_pages.fresh_sections` in `compose_recipe`); never re-pour spent fillers.
- Route composition replaces only represented items (`replace_desk_pages`); batched route bands state their batch item ids on the page; desk_id survives breather/opener sections; `printed()` lives in `critic/printed_policy.py`.

## 8. Tests and proofs (evidenced)
- Reproduced base reds before changes: stories 15.86 s / 23 s; desk a4 57.79 s / 64 s; phone 78.89 s / 86 s.
- After fixes: stories live-day 17.28 s / 28 s pass; critic membership+rundown 35 passed 0.27 s; More/cover pairing/pairing returns/desk forms 42 passed 13 s; probes: fullstory/heavy/live-11-16/live-11-28/room-wire once rows empty.
- Final timings/checks to fill after the final revision pass.

## 9. Estimates
- `evidenced`: D59 is the contract for stories; desk-flow once rows were real product/critic defects across 4 mechanisms (printed authority, recipe filler state, route page replacement/batch ids, desk leftovers/read ids).
- `unevidenced`: whether CI without corpus skips both files (requires corpus gate); long-term style effects of membership split.

## LOG
```jsonl
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_stories_phase2.py::test_the_live_day_prints_member_lines_with_keys_and_no_repeat", "exit": 1, "why": "base red: printed no ALSO lines, warm 15.86s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_desk_flow.py::test_a_captured_days_desks_print_in_order_and_every_item_once[a4]", "exit": 1, "why": "base red: once.missing 57.79s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_desk_flow.py::test_a_captured_days_desks_print_in_order_and_every_item_once[phone]", "exit": 1, "why": "base red: once.missing 78.89s"}
```
