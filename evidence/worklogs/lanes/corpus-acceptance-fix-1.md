# corpus-acceptance-fix-1 — work log

**Wall clock:** 2026-12-20T19:06:31-05:00 → lane commit on 2b8bd7be0   **Commands:** 20+   **Guarded seconds:** unknown
**Tip at start:** 2b8bd7be0   **Tip at end:** this lane commit   **Files touched:** 11
**Pass2 lane:** lane/corpus-acceptance-fix-1-pass2 from 47a8bfbd6; status: fixes review-corpus-acceptance-fix-1 blockers 1-3; fresh review needed; no push/main merge.

## LOG

```jsonl
{"t": "2026-12-20T19:06:31-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "TDT_CORPUS_DIR=/private/tmp/wt-corpusaccept/harness-local/corpus/real ../.venv/bin/python -B -m pytest tests/test_curated_desk_paper_truth.py -k 'fullstory_phone_gap or stripped_more' -q -p no:randomly --timeout=0", "exit": 1, "why": "base red 2 failed: More rows 6 vs 7 and phone p9 slack 2 vs 18 (112-file ambient picture cache)"}
{"t": null, "stamp": "none", "cmd": "probe 23244e3b6 vs 549f506b6 with 13-withheld canonical picture cache", "exit": 0, "why": "23244 pins hold (phone 39p slack1821 p9 band18 More7); 549f alone gives 39p slack3507 p9 no band; 112-cache gives 41p slack4252 More6 at both commits"}
{"t": null, "stamp": "none", "cmd": "TDT_CORPUS_DIR=... pytest tests/test_curated_paging_reserve.py -q", "exit": 1, "why": "RED before product fix: reserve 200 reduced every last-section page, 3 pages instead of 2 ([258,242,354] vs [32,74])"}
{"t": null, "stamp": "none", "cmd": "pytest tests/test_curated_paging_reserve.py tests/test_curated_compose_page.py tests/test_curated_book.py tests/test_curated_pour.py tests/test_curated_pour_rundown.py -q", "exit": 0, "why": "GREEN product fix + neighbors: 16 passed in 0.19s then 74 passed in 2.62s"}
{"t": null, "stamp": "none", "cmd": "TDT_CORPUS_DIR=... pytest tests/test_curated_desk_paper_truth.py -q", "exit": 0, "why": "GREEN owning corpus file at tip with tracked 14-address withheld manifest: 6 passed in 187.36s"}
{"t": null, "stamp": "none", "cmd": "TDT_CORPUS_DIR=... pytest tests/test_page_hashes.py -q", "exit": 0, "why": "after deliberate page_hashes --write for the last-page-reserve fix: 16 passed in 1.17s"}
{"t": null, "stamp": "none", "cmd": "PYTHONDONTWRITEBYTECODE=1 uv run python backend/tests/page_compositions_baseline.py --write", "exit": 0, "why": "re-pinned 52+52 composition pages after the same product fix; both nights wrote"}
{"t": null, "stamp": "none", "cmd": "TDT_CORPUS_DIR=... pytest tests/test_curated_desk_truth.py tests/test_curated_desk_more_restate.py tests/test_curated_band_rows.py tests/test_page_end_hole.py -q", "exit": 0, "why": "neighbors green: 15 passed in 117.70s"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=2b8bd7be0", "exit": 1, "why": "ruff F401 on re-exported carries_a_dominant; fixed import to paging_seam; rerun below"}
{"t": null, "stamp": "none", "cmd": "TDT_CORPUS_DIR=... pytest tests/test_curated_variety.py -q", "exit": 1, "why": "10 passed 1 failed: room-wire picture share 0.435897 stale -> 0.461538; re-pinned from measured signatures"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=2b8bd7be0", "exit": 0, "why": "GREEN static after import fix and variety/page-composition re-pins"}
{"t": null, "stamp": "none", "cmd": "make land-corpus", "exit": 124, "why": "real-corpus stage hit the 1800 s cap under the 2-worker laptop-shared profile on a loaded machine: 0 failed test(s) named, process killed, no evidence/corpus_quality.json written"}
{"t": null, "stamp": "none", "cmd": "PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python -B -m pytest tests/test_curated_paging_reserve.py -q -p no:randomly --timeout=0", "exit": 1, "why": "pass2 RED before product fixes: 3 failed 2 passed - crowned last page 2 crowns vs 1, next_page crowned state extra trial records, non-composed last section earlier-page slack 94 vs 100 under reserve"}
{"t": null, "stamp": "none", "cmd": "PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python -B -m pytest tests/test_curated_paging_reserve.py -q -p no:randomly --timeout=0", "exit": 0, "why": "pass2 GREEN after CrownedFiller state restore + last-page-only pour_section reserve: 5 passed in 0.21s"}
{"t": null, "stamp": "none", "cmd": "PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python -B -m pytest tests/test_curated_paging_reserve.py tests/test_curated_compose_page.py tests/test_curated_pour.py tests/test_curated_pour_rundown.py -q -p no:randomly --timeout=0", "exit": 0, "why": "pass2 product/unit neighbors: 49 passed in 1.09s"}
{"t": null, "stamp": "none", "cmd": "PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python -B -m pytest tests/test_curated_book.py -q -p no:randomly --timeout=0", "exit": 0, "why": "pass2 book neighbor: 27 passed in 1.82s"}
{"t": null, "stamp": "none", "cmd": "TDT_CORPUS_DIR=... ../.venv/bin/python -B -m pytest tests/test_page_hashes.py -q -p no:randomly --timeout=0", "exit": 0, "why": "pass2 page hashes: 16 passed in 1.30s"}
{"t": null, "stamp": "none", "cmd": "PYTHONDONTWRITEBYTECODE=1 TDT_CORPUS_DIR=... .venv/bin/python -B backend/tests/page_compositions_baseline.py", "exit": 0, "why": "pass2 baseline compare: 52/52 pinned pages match on day-2026-12-01-refetched and 52/52 on day-2026-11-30-refetched"}
{"t": null, "stamp": "none", "cmd": "TDT_CORPUS_DIR=... ../.venv/bin/python -B -m pytest tests/test_curated_desk_paper_truth.py -q -p no:randomly --timeout=0", "exit": 1, "why": "pass2 truth first run: 5 passed 1 failed in 216.36s - new ambient guard test expected served-empty fixture dir to hold withheld files; test bug, fixed below"}
{"t": null, "stamp": "none", "cmd": "TDT_CORPUS_DIR=... ../.venv/bin/python -B -m pytest tests/test_curated_desk_paper_truth.py -q -p no:randomly --timeout=0", "exit": 0, "why": "pass2 truth rerun at fixed tree: 6 passed in 220.90s; truth pins re-proven with tracked 14-withheld manifest + isolated tmp cache"}
{"t": null, "stamp": "none", "cmd": "TDT_CORPUS_DIR=... ../.venv/bin/python -B -m pytest tests/test_curated_variety.py -q -p no:randomly --timeout=0", "exit": 0, "why": "pass2 variety: 11 passed in 188.97s; existing variety pins unchanged"}
{"t": null, "stamp": "none", "cmd": "PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B scripts/context_map.py --check", "exit": 1, "why": "pass2 confirmed stale map before write (same blocker 2 at tip); regenerated LAST after worklog/commits below"}
{"t": null, "stamp": "none", "cmd": "PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B scripts/context_map.py --write && scripts/context_map.py --check", "exit": 0, "why": "pass2 regenerated map LAST after worklog: 707 docs, 561 orphans; --check green"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=2b8bd7be0", "exit": 0, "why": "pass2 static green for 8 changed python files: ruff/format/pyrefly, context-map, vulture 0 new, sizes 0 over budget/ceiling, import-contracts green, comments 0 unmarked added"}
```

## 1. Where I started, and why there

Started at tip 2b8bd7be0 in /private/tmp/wt-corpusaccept (git coworktree add from wt-land79, branch lane/corpus-acceptance-fix-1). Reproduced the named 2/19 truth red with the corpus present. The brief's leading-cause hypothesis (549f506b6) was only part of the story.

## 2. The recon that paid, and the recon that did not

Paid: (1) comparing pinned commits 23244e3b6 and 549f506b6 under two picture caches: the ambient 112-file cache makes both commits fail with More 6 and 41 pages, while the canonical 13-withheld state makes 23244 pass and 549f fail at p9; (2) tracing 549f's dedupe of returned pairing rows to the trailing returned section disappearing, which made news the last body section, so `paging.place` applied the end-panel reserve to every page of that composed section; (3) checking the pinned withheld capability: the moved tip prints 14 addresses, adding MB-ADAS-day-3-of-5-1440x1080.jpg, so the pin manifest must carry 14, not 13. Did not pay: assuming the picture cache was only a compose-cache artifact; varying only compose cache hid the picture-cache dependency.

## 3. Decisions, and what decided them

- Product fix: `paging.place` / new `paging_seam.next_page` reserves end-panel room only when the page actually finishes the last section, restoring the full page room for earlier pages and falling back to a full last page (back cover) if reserving would only split the page. This preserves 549f's correct once-per-desk print (duplicate rows removed) and restores p9's From More band, total slack 1391 <= 2718, 36 pages. The same reserve-every-page pattern in pour_section is left as a named followup.
- Test fix: tracked picture capability manifest `backend/tests/fixtures/curated_desk_paper_truth_pictures.json` (14 withheld addresses, none served) + isolated temp compose/picture cache in `test_curated_desk_paper_truth.py`, adapted from the unmerged pin-stability lane f4c3d526c to tip's `resolve_day_input` API; ambient-cache independence guard included.
- Re-pins with evidence: truth pins (phone 36p, p9 18, p23 26, a4 19p/424, wide bands [(11,18,2),(16,18,1)]); `page_hashes.json` (6 plans); `page_compositions_baseline.json` (52+52 pages); `test_curated_variety.py` REAL (fullstory 37/.351351, live-28 28/.321429, events 28/.321429, room-wire 39/.461538), CONSECUTIVE, mean, PAIRS fullstory-live 0.127. No guard weakened; BASE_PHONE_SLACK 2718 kept.
- Kept receipt schema unchanged and did not touch scripts/land_suite_config.py, land_rows.py, land_corpus.py (peer lanes own widening/missing-receipt refusal).

## 4. Dead ends, with their price

One probe imported `sum` from the test module and crashed after composing; recomputing signatures cost ~4 min. One concurrent page-compositions run was stopped after the baseline was rewritten; the focused rerun is the evidence. Tried `check_sizes --write` mentally for paging.py; split dominance/reserve seam to `paging_seam.py` instead of raising a budget.

## 5. What I could not find

No commit message named the reserve-every-page behavior; it surfaced only from tracing room_px 783/912 vs 578/707 across 549f. Did not run the full land-suite or verify-fast (brief forbids); make land-corpus hit its 1800 s cap under the 2-worker laptop-shared profile on a loaded machine with 0 failed tests named and wrote no evidence/corpus_quality.json. The stage also still omits test_curated_desk_paper_truth (G2) and the missing-receipt refusal is owned by corpus-stage-coverage-1 / corpus-stage-hardening-1.

## 6. Where I waited

Owning truth file 187.36 s; variety/page-compositions re-measure ~4-5 min each under shared-machine CPU contention; page-compositions baseline writer 250 s.

## 7. What I would delete, and what I would keep

Delete the ambient-cache coupling in the truth pin (done) and the per-page reserve (done for composed pages); keep 549f's dedupe, the once/band-strip/printed-identity assertions, and both withheld/warm arms. Followup: pour_section reserve path and stage coverage of test_curated_desk_paper_truth are owned elsewhere.

## 8. What I would tell the next lane, in three lines

1. Measure both commits under the same controlled picture capability before blaming a product commit; ambient cache flips this day.
2. When a dedupe makes a composed section last, check end-panel reserve per page; 4 rows/page with 340 px air is reserve, not paper truth.
3. The moved tip prints 14 withheld addresses; update the manifest, not the assertion count alone.

## 9. Honest numbers

- Base truth red: 2 failed (More 6 vs 7; p9 slack 2 vs 18), corpus present, 112-picture cache; same 2 fail at 23244e3b6 under that cache.
- Controlled 14-withheld truth: 6 passed in 187.36 s; paging reserve RED 1 failed -> GREEN 1 passed; neighbors 15 passed in 117.70 s; product/unit neighbors 74 passed in 2.62 s.
- Derived re-pins: page_hashes 16 passed; page_compositions_baseline 52+52; variety REAL/CONSECUTIVE/MEAN/PAIRS updated from measured signatures.
- Size/comments: 0 over budget/ceiling, 0 unmarked comments added; static green after import fix.
- Land-corpus: `make land-corpus` exit 124 after 1800.0 s (2-worker profile); 0 failed tests named before the kill; no receipt written/digest. Focused owning truth file 6 passed before the seam split; truth-targeted check after split 3 passed; static green; page/variety re-pins updated from measured signatures.

## 10. Tools I did not use, and why

- `make explain` — `not_used`: read the truth test, flow, paging and band code directly.
- `make cost` — `not_needed`: focused timings measured directly.
- `make verdict` — `not_used`: focused owner/neighbor tests and land-corpus only, no full suite.
- `make lanes` — `not_used`: single-lane private worktree.

## Report block — pass2 (corpus-acceptance-fix-1-pass2)

### Lane status
- Pass1 tip 47a8bfbd6 had 3 review blockers; pass2 fixes them at this tip: (1) CrownedFiller mutable state (`crowned`, `companions`) captured/restored in `paging_seam._filler_state`/`_restore_filler`, plus positive crowned-last-page and reserve-holds-last-page tests and last-page-only reserve for non-composed sections in `pour_section._place`; (2) `evidence/context-map.json` regenerated LAST and `--check` verified; (3) this report block and lane status added. Prior review JSON untouched; fresh review needed; no push/merge main.

### Reframe + Ambition
- Reframe: restore is a snapshot of every mutable filler field, not just the base class; the end-panel reserve belongs to the page that finishes the edition, not every page; a guard must bind the real capability key and tmp paths, not a dead global name.
- Ambition: Altitude — make the three review blockers genuinely fixable-green, with the reviewer able to reproduce red→green from tests alone; Depth — probe with real `pour`, assert exact CrownedFiller state equality and positive reserve slack on a finishing last page, and align non-composed pour with the last-page-only docstring; Range skipped (narrow defect fix with deterministic tests).

### TDD red → green (pass2)
- RED before product code: `PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python -B -m pytest tests/test_curated_paging_reserve.py -q -p no:randomly --timeout=0` exit 1, 3 failed 2 passed (crowned last page gave 2 crowns vs 1; `next_page` restored state kept 2 extra crown records; non-composed earlier page slack 94 vs 100 under reserve). New positive-reserve test passed RED too and would fail if reserve were ignored (held[-1] 258 > base[-1] 149, held[-1] >= 200).
- GREEN: same command exit 0, 5 passed in 0.21s.
- Neighbors: `test_curated_paging_reserve.py test_curated_compose_page.py test_curated_pour.py test_curated_pour_rundown.py` exit 0, 49 passed in 1.09s; `test_curated_book.py` exit 0, 27 passed in 1.82s; `test_page_hashes.py` exit 0, 16 passed in 1.30s; `page_compositions_baseline.py` compare exit 0, 52/52 on both nights.
- Truth: full `test_curated_desk_paper_truth.py` first run exit 1, 5 passed 1 failed in 216.36s (new ambient guard expected served-empty fixture dir to hold withheld files); fixed fixture-path assertion to manifest served hashes; rerun exit 0, 6 passed in 220.90s at fixed tree (truth pins re-proven, no guard weakened).
- Static: `make verify-static-changed BASE=2b8bd7be0` exit 0 green for 8 changed Python files (ruff/format/pyrefly, vulture 0 new, sizes 0 over budget/ceiling, import-contracts, comments 0 unmarked added, context-map green after LAST regeneration 707 docs/561 orphans); context-map `--check` was exit 1 before regeneration.

### Perf
- No production hot-path perf claim; state capture adds two shallow list copies per reserve trial and pour_section uses one `own_end` check, bounded/negligible. Measured before/after behavior on same probes: duplicate crowns 2/3/3 at reserve 200/300/500 → 1 each; non-composed earlier page reserve-200 vs reserve-0 slack 94 vs 100 → 100 vs 100. Focused timings: unit 49 passed 1.09s; book 27 passed 1.82s; page_hashes 16 passed 1.30s; truth full 6 passed 220.90s under a loaded shared machine.

### Cleanup
- Removed dead `PICTURE_CACHE` monkeypatch; truth guard now asserts manifest served-empty fixture files under tmp and the real withheld `input_key` capability; no temp probe files tracked; .venv is ignored local bootstrap; no tracked file added after context-map; worktree clean; no receipt written; no push/merge main.

### Friction
- Dead `PICTURE_CACHE` monkeypatch in the truth test patched a name no code reads → the guard passed while proving nothing and cost a review followup/pass2 cycle → tie guards to the real manifest `input_key` and tmp fixture paths (done).

### Limits and followups
- No full suite, `make verify-fast`, browser, seam check, or observed lake run in pass2; prior lake brief remains UNKNOWN with 0 of 10 required test files executed at the reviewed sha (focused direct runs only). No `evidence/corpus_quality.json` receipt; pass2 did not rerun `make land-corpus` (pass1 exit 124 after 1800 s on the 2-worker laptop profile, 0 failed named, no receipt/digest). Receipt regeneration stays on the merged corpus-stage tree.
- Live `desk_paper_truth` red owned here: pass2 keeps the tracked 14-withheld manifest and isolated tmp station cache; full truth file is 6 passed at tip.
- Baseline provenance limit: pass1's baseline re-pin 7c33ddedb predates 549f/merges and rewrote all 52 pages/night (base 36/38 → 52/52; body 17/18 → 34/33; news 11 → 10); the write conflates prior-drift moves with this reserve fix and records no per-move desk attribution. Pass2 compare matches 52+52 and preserves the pins; followup for the composition/pin steward to re-pin from an integrated base and attribute moves per desk before treating the pins as this lane's proof.
- `test_curated_spine.py::test_the_corpus_pages_have_no_band_hole_over_the_limit` was stopped during pass2 after a >60 s stuck-test report under CPU contention from concurrent lanes; not claimed green. Variety: `test_curated_variety.py` 11 passed in 188.97s at tip.
