# curated-band-gap-fill-1 — work log

## LOG

```jsonl
{"t": "2026-12-19T17:20:44-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~17:21", "stamp": "derived", "cmd": "git coworktree add -b lane/curated-band-gap-fill-1 /tmp/wt-bandgap1 lane/curated-band-fixture-once-1-pass2", "exit": 0, "why": "worktree at base 54ecb585c; corpus present"}
{"t": "~17:24", "stamp": "derived", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_desk_paper_truth.py::test_the_fullstory_phone_gap_takes_its_band_from_more_and_strips_the_row", "exit": 1, "why": "red at base 54ecb585c: production station fullstory phone p9 has no band (slack 344 px)"}
{"t": "~17:35", "stamp": "derived", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_edition_shape.py backend/tests/test_curated_band_pool.py", "exit": 0, "why": "19 passed on real compose after retiring band_paper and moving spares to More leftovers"}
{"t": "~17:46", "stamp": "derived", "cmd": "uv run pytest -q -p no:randomly --timeout=0 backend/tests/test_curated_large_band.py backend/tests/test_page_end_side_picture.py backend/tests/test_page_end_hole.py backend/tests/test_curated_desk_paper_truth.py backend/tests/test_curated_page_end_desk.py backend/tests/test_curated_printed_ids.py", "exit": 0, "why": "34 passed in 98.87 s (synthetic band 26, truth pins 3, desk/printed 5)"}
{"t": "~17:52", "stamp": "derived", "cmd": "mutation A: band_rows.printed_elsewhere returns PrintedIds.of_pages(pages) incl More rows -> integration 5 failed/14 passed; production p9 red", "exit": 1, "why": "disabling More-row offers reds the band tests; restored clean"}
{"t": "~17:57", "stamp": "derived", "cmd": "mutation B: band_rows.strip_more_rows no-op -> new test failed (More row present); production p9 failed once.twice band,rundown", "exit": 1, "why": "re-enabling duplicate reds once/strip tests; restored clean"}
{"t": "~18:00", "stamp": "derived", "cmd": "uv run python scripts/page_hashes.py --write && --check", "exit": 0, "why": "4 of 6 cheap plans moved; wrote baseline, 6 of 6 match"}
{"t": "~18:04", "stamp": "derived", "cmd": "uv run python scripts/page_compositions_baseline.py --write && --check", "exit": 0, "why": "baseline already stale at base; refreshed via new tracked writer, 2 nights match"}
{"t": "~18:05", "stamp": "derived", "cmd": "uv run python scripts/static_delta.py --base 54ecb585c", "exit": 0, "why": "static_delta PASS 0 introduced; ruff/format/pyrefly/sizes clean after ruff fixes"}
{"t": "~18:05", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed 54ecb585c; full --quiet; check_comments --changed", "exit": 0, "why": "0 over budget/ceiling; 0 unmarked comments added"}
{"t": "~18:05", "stamp": "derived", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 54ecb585c", "exit": 0, "why": "seam gate passed for curated touched seams"}
{"t": "~18:22", "stamp": "derived", "cmd": "make verify-static-changed BASE=54ecb585c", "exit": 0, "why": "green for 14 python files: 20 helper tests, ruff/format/pyrefly, comments 0, sizes 0 over, seam, context-map, vulture 0 new"}
{"t": "~18:32", "stamp": "derived", "cmd": "make verify-changed BASE=54ecb585c", "exit": 2, "why": "NOT MEASURED: selected 273/891 test files (2578 nodes) from imports+pytest; tests hit the 600 s cap (exit 124) before any result; owning test files run directly green"}
```

**Wall clock:** 2026-12-19T17:20:44-05:00 → ~18:40-05:00 (~80 min)   **Commands:** 13 named   **Guarded seconds:** ~150 s owning tests (verify-changed 600 s cap separate)
**Tip at start:** 54ecb585c   **Tip at end:** 8b1dc68e79b95fc9b0b9c47ac6464441ddeda6b4   **Files touched:** 27 (product 5 + tests/fixtures 8 + pins 5 + docs 3 + worklog/STATE 2 + new script 1 + derived context-map/concepts/inventory/reachable/size pins/wall stamps 6; exact list in `git diff --name-only 54ecb585c`)

## 1. Where I started, and why there
Read docs/harness/HEAD.md, AGENTS.md, ADRs 0114/0121, docs/composition-engine.md, flow/band.py, flow/printed.py, flow/more_entries.py, flow/pages/page_end.py and page_end_hole.py, flow/furniture/more.py, and the prior band worklogs/reviews. The production station compose (page_png/cached_compose with the warm picture cache) of fullstory-2026-11-16 phone at base 54ecb585c is 40 pages; p9 has slack_px 344 and no band. Direct compose has 28 pages p9 slack 53. The More pages (p36/37) hold 9 rows in primitives, rids and refs; `PrintedIds.of_pages` includes them, so `fill_last_page` blocks every band candidate and every form refuses `no_line_fits`. Main's p9 printed `From More · 3` but also duplicated those three stories on More p31/p32 (no once truth).

Approach: own the offer/emission seam in product code. Keep `PrintedIds.of_pages` as the once authority; add `flow/band_rows.py` to (a) identify More rows, (b) compute printed-elsewhere ids excluding More rows for offers, (c) bring `unprinted_pool` in line with More's real remainders (`rundown_more` and `desk.*.left`), (d) strip a taken More row from More primitives, rids and refs and repoint refs to the band page. Second user: the reader sees a real page-end band from More material with the story printed once; other desks/days follow data alone. Refute: production station compose of fullstory phone p9 has a From More band, small slack, once 0, and no banded id left in More.

## 2. The recon that paid, and the recon that did not
- Paid: reproduced the production station path (variants + RhythmJudge + cannot_serve stems + a4 cut_ends + goodbye) -> 40 pages, p9 slack 344; the 6 absent pictures (warm cache) are why the station paper differs from direct compose.
- Paid: `more_entries._pool` / `unprinted_pool` omitted `rundown_more` and `desk.*.left`; the real fullstory More leftovers (edfa6821, f3cce6b3, fc51940c) live there, not in `plan.order` or `desk.item_ids`. More's own `_held` reads `desk.*.left` through the ledger.
- Paid: synthetic `_with_spares` was still fixture-drifting when it put m* in pairings; moving them into valid `rundown_more` + `desk.news.left` makes real compose put them in More rows and lets the new strip test bite.
- Did not pay: trying to make More head/source counts recompute after a strip inside `fill_last_page`; the row strip is the owner-chosen scope and the aggregate-count limitation is stated in decisions.

## 3. Decisions, and what decided them
- Product seam (owner Fork A): More rows and the desk's own remainders are real band offers; `band_rows.strip_more_rows` removes the More row and repoints refs after the band settlement. Cost to reverse: delete band_rows and restore `PrintedIds.of_pages` in page_end; duplicate returns.
- `unprinted_pool` moved to `band_rows` and now includes `rundown_more` + `desk.*.left`; `more_entries` re-exports it; `desk_offer_ids` includes the same desk's remainders; `page_end_hole` offers those remainders for desk holes. This is the one offer owner for band and probe tests.
- Retired `band_paper` withholding hack: nine integration tests call real `compose` on a valid plan whose spares are More leftovers; added `test_curated_band_rows.py` for strip/once and the production station pin for fullstory phone p9 + a4.
- Added tracked writer `scripts/page_compositions_baseline.py` (compact JSON matching old format) because the baseline was already stale at base 54ecb585c (same moved pages reproduced there); refreshed page_hashes with `scripts/page_hashes.py --write`.
- Docs: docs/composition-engine.md page-end paragraph and docs/decisions.md ruling entry record the seam and its measured numbers/limitation.

## 4. Dead ends, with their price
- Believed `band_rows.printed_elsewhere` change alone would be enough for synthetic tests; the fixture still put spares in returned pairings and printed_elsewhere blocked them; fixed by moving spares to More leftovers (~10 min).
- Believed the first left_in_more cleanup was harmless; its second loop erased `desk.news.left` item_ids, so More rows had no spares and the strip test passed under mutation; caught by mutation B and fixed by skipping More-destination/left numbers (~5 min).
- Believed `check_sizes.py --write` should record lowered budgets; it rewrote 1912-file budget rows and dropped tiny entries; reverted `scripts/size_budgets.json` and kept 0 over from the gate (~2 min).

## 5. What I could not find
No tracked writer existed for `page_compositions_baseline.json`; the reviewer's ad hoc-script note is now addressed by `scripts/page_compositions_baseline.py`. The More head/desk/source counts and front `+N more in More` lines are still composed before the band; a complete live re-count needs a second More composition pass, which this lane does not build and records as a limitation.

## 6. Where I waited
No external wait; fullstory station compose test takes ~6-26 s depending on the warm-cache compose, and the 34-test synthetic+truth group took 98.87 s. The composition-baseline writer composed both measured nights in ~37 s.

## 7. What I would delete, and what I would keep
Delete the `band_paper` withheld-facts helper (done) and keep the 26 synthetic band tests untouched as the independent negotiation oracle. Keep the critic `once` rule as the independent second judge of the strip.

## 8. What I would tell the next lane, in three lines
1. More's real offer pool is `rundown_more` + `desk.*.left` (ledger) plus More rows; `unprinted_pool` now re-exports that pool and `band_rows.strip_more_rows` strips primitives/rids/refs after settle.
2. Run the production station compose (warm picture cache + a4 cut_ends + goodbye) to see fullstory phone p9; direct compose gives a different 27/28-page paper with p9 slack 53.
3. Mutations: block More offers (`printed_elsewhere` includes More rows) reds 5 integration nodes + phone p9; no-op `strip_more_rows` reds `once.twice band,rundown` and the synthetic strip test.

## 9. Honest numbers
- Base station fullstory phone p9: 40 pages, slack_px 344, 0 band primitives (evidenced probe); after fix: 43 pages, p9 slack_px 18, label `From More · 1`, 1 band story, once 0, More rows stripped; a4 p11 2-story band slack_px 18 (evidenced by production cache bundle).
- Nine integration tests rewritten to real compose: 19 passed in 4.82 s (evidenced); synthetic + truth group 34 passed in 98.87 s (evidenced); new strip/once test + production p9/a4 test 2 passed in 6.62 s (evidenced).
- Mutations: A block More offers -> integration 5 failed/14 passed + production p9 failed (evidenced); B no-op strip -> synthetic strip test failed + production p9 `once.twice band,rundown` failed (evidenced).
- Pins: page_hashes 4/6 moved -> written, 6/6 match; page_compositions baseline was red at base (31/32 pages moved, 2 keys absent), and base vs subject composition also differed on 6 pages/night caused by this lane (cover#1 read time, contents#1, body#3 new band, body#16/17 More strips, news#11 new band, colophon excluded) — the refresh re-pinned both stale and lane-caused moves via tracked writer scripts/page_compositions_baseline.py (one writer), 2 nights match.
- Static: verify-static-changed BASE=54ecb585c green (14 files, 20 helper tests, ruff/format/pyrefly, comments 0, sizes 0 over, seam, context-map, vulture 0 new); static_delta PASS 0/0/0; check_sizes 0 over budget/ceiling; log-lint 0 red; tip-audit 97/98 (only stale lander suite receipt) 0/4 walls stale; rederive clean 0/4 walls after each derived refresh.
- Scoped test gate gap: make verify-changed BASE=54ecb585c selected 273/891 files (2578 nodes) by imports+pytest and hit the 600 s cap (exit 124) -> exit 2 NOT MEASURED, 0 results; owning groups were run directly green instead (19 integration, 34 synthetic+truth, 2 new, pin tests).

## Trial merge / conflict notes (pass2 record)
- vs land/land-79 0d2fa215b: clean fast-forward, merge tree equals subject tree 0112a7fdb; vs origin/land/final5 746ebe584, land/final5 3fa1113ef, local/land/final5 9d7585a78 exit 0.
- vs lane/watching-native-title-1 46893505f: 8 derived/state conflicts (STATE, page_compositions_baseline.json, concepts, context-map, concepts.json, size_budgets, test_check_sizes_write_tree, tip_stamps; 4 pre-existing + 4 new).
- vs watching-native-title-1-pass2 16b2cecfc: now 9 conflicts adding backend/tests/test_curated_page_compositions.py; duplicate tracked baseline writers (this lane scripts/page_compositions_baseline.py vs pass2 backend/tests/page_compositions_baseline.py) both refresh backend/tests/page_compositions_baseline.json; pass2 also replaces pre-existing red test_the_atelier_spine_prints_the_refetched_native_title. Lander: merge watching-pass2 first, keep one writer path and imports, take pass2 native-title test, re-run size pins, rederive, context_map last, re-run land-suite at merged tip.
- Pass2 ownership convention: lane/curated-band-gap-fill-1-pass2 owns the band/crown/More-restatement followups on base 8b1dc68e7; no merge/push.

## Ambition and reframe
- **Altitude:** beyond making the p9 test green, the outcome is that the paper's gap fill and its once truth are one product rule on real material: a From More band fills fullstory phone p9 (344 px -> 18 px) and a4 p11 from More's own leftovers, while the taken row leaves More so no story prints twice; the fixture-withholding hack is retired instead of hiding the seam.
- **Depth:** traced the production station path (picture-cache stems, variants, a4 cut_ends), found the real offer gap in `more_entries._pool` (omits `rundown_more`/`desk.*.left`) and `PrintedIds.of_pages` (counts More rows as blocks), then built one `band_rows` authority for offers, strip and refs; proved both sides with mutations (block offers / no-op strip) and the independent critic `once` rule, not just a green test.
- **Range:** borrowed the ledger/fixture-truth method (construct a valid editorial plan where spares are More remainders like the real corpus) and the emission/consistency framing from critic membership; kept the 26 synthetic negotiation tests as the second oracle. **Reframe term:** this is an **offer-surface / emission-surface consistency seam** problem, not a band-selection or fixture bug; rival shapes were fixture-only unreachable C (rejected) and duplicate printing like main (sign: once.twice band,rundown), while the chosen product seam has the sign that real More rows/remainders are offered and then stripped.

## 10. Tools I did not use, and why
- `make explain`: `not_used` — brief named files and commands directly.
- `make cost`: `not_used` — no benchmark hot-path target in scope; compose timing reported as wall seconds.
- `make verdict`: `not_used` — no merge/land; lander folds after review.
- `make lanes`: `not_used` — single lane worktree.
