# backend-reds-at-land77-1 — fresh-clone/CI reds at floor 8b4a44baa

## LOG
```jsonl
{"t":"~12:20","stamp":"derived","why":"lane start"}
{"t":null,"stamp":"none","cmd":"git coworktree add -b lane/backend-reds-at-land77-1 /tmp/wt-br77 origin/land/final5","exit":0,"why":"worktree at floor 8b4a44baa"}
{"t":null,"stamp":"none","cmd":"git clone --shared /Users/dkat/Documents/cs/tea-pgstack /tmp/fresh-br77; checkout 8b4a44baa; uv sync --locked; fresh DBs dailytea_br77_test/slow migrated","exit":0,"why":"fresh-clone baseline setup"}
{"t":"12:50","stamp":"observed","cmd":"CI=true uv run pytest backend/tests harness/tests -q -m 'not slow' (fresh clone 8b4a44baa, no npm ci)","exit":1,"why":"BASELINE fast: 16 failed, 5777 passed, 226 skipped, 1113.66 s"}
{"t":"12:47","stamp":"observed","cmd":"CI=true uv run pytest backend/tests harness/tests -q -m slow (fresh clone 8b4a44baa)","exit":1,"why":"BASELINE slow: 19 failed, 792 passed, 45 skipped, 1 error, 464.34 s"}
{"t":null,"stamp":"none","cmd":"npm ci in /tmp/fresh-br77/frontend && pytest test_visibility_vitest_e2e.py::test_vitest_execute_run_is_red_in_summary_show_and_lake","exit":0,"why":"needs CI npm ci; 1 passed 3.28 s"}
{"t":null,"stamp":"none","cmd":"uv run pytest <9 fixed files incl. slow read_path/picture_page_need/readable_404> -q (worktree)","exit":0,"why":"58 passed in 14.67 s"}
{"t":null,"stamp":"none","cmd":"uv run pytest <2 source_plugin DB files> -q (worktree)","exit":0,"why":"2 passed in 37.95 s"}
{"t":null,"stamp":"none","cmd":"uv run pytest <8 remaining fixed files> -q (worktree)","exit":0,"why":"47 passed in 24.43 s"}
{"t":null,"stamp":"none","cmd":"uv run pytest backend/tests/test_edition_plan_wire.py -q (worktree)","exit":0,"why":"10 passed in 5.93 s"}
{"t":"12:46","stamp":"observed","cmd":"git commit 'fix(backend): clear fresh-clone reds at 8b4a44baa ...'","exit":0,"why":"aca7c093f"}
{"t":"12:59","stamp":"observed","cmd":"git commit 'fix(backend): remaining fresh-clone reds at 8b4a44baa ...'","exit":0,"why":"3fb30a169"}
{"t":"13:06","stamp":"observed","cmd":"git commit 'fix(test): plan wire stored-plan compat uses CURRENT_VERSION'","exit":0,"why":"1c394de55"}
{"t":"13:09","stamp":"observed","cmd":"git commit 'fix(static): mark escape truth-stage comment ...'","exit":0,"why":"99d0b9916"}
{"t":null,"stamp":"none","cmd":"uv run python scripts/rederive.py (3fb30a169 tree)","exit":0,"why":"size_budgets 452->430, 264->245, 364->335; concepts.json/docs/concepts.md; report/stamps skipped dirty tree"}
{"t":null,"stamp":"none","cmd":"uv run python scripts/check_sizes.py --changed 8b4a44baa","exit":0,"why":"23 changed files, 0 over budget, 0 over ceiling"}
{"t":null,"stamp":"none","cmd":"uv run python scripts/check_comments.py --changed 8b4a44baa","exit":0,"why":"0 unmarked comments added"}
{"t":null,"stamp":"none","cmd":"uv run harness/bin/harness.py check --fail-on-seam --base 8b4a44baa","exit":0,"why":"no seam touches detected"}
{"t":null,"stamp":"none","cmd":"make verify-static-delta BASE=8b4a44baa","exit":0,"why":"static_delta: PASS (new 0, pre-existing 9)"}
{"t":null,"stamp":"none","cmd":"CI=true uv run pytest backend/tests harness/tests -q -m slow (fresh clone /tmp/fresh-br77-after at 1c394de55)","exit":0,"why":"AFTER slow: 811 passed, 45 skipped in 275.29 s (4:35)"}
{"t":null,"stamp":"none","cmd":"CI=true uv run pytest backend/tests harness/tests -q -m 'not slow' (fresh clone /tmp/fresh-br77-after at 99d0b9916, npm ci done)","exit":0,"why":"AFTER fast: 5793 passed, 226 skipped, 856 deselected, 4 xfailed in 655.86 s (10:55)"}
```

## 1. Where I started
Read HEAD/HOWTOs and brief; handoff worklog `backend-freshclone-7-reds-1.md` is absent. Fresh clone at `8b4a44baa` (`git clone --shared`, `uv sync --locked`, fresh migrated DBs, `CI=true`): fast **16 failed / 5777 passed / 226 skipped** (1113.66 s); slow **19 failed / 792 passed / 45 skipped + 1 error** (464.34 s). Prior lane `d922ee52b` (local branch) was never landed; its 7 reds still red at floor and re-fixed.

## 2. Recon that paid / did not
Paid: baseline logs; git history of `reader_plan.py`/stored-compat test (bad split lost f18ecdb4f's update); prior branch diff; `git log -S _etag_body` (weak contract lost in a merge).
Did not pay: `pytest --collect-only` under load avg 26+ (120 s timeout); long sed reads of comment-heavy modules.

## 3. Causes and fixes
Fast 16:
- `test_owed_all_slots`: `owed_rows` used duplicate lead-only `owed_address`; now walks `owed_addresses` per row; duplicate deleted.
- `test_picture_worker_client`: `_whole_from` caught `ResponseTooLargeError` as transport; split to `picture_whole.py`, maps to `Decoded(refused=True)`.
- `test_telemetry_defaults` + `test_worker_ingest_telemetry` ×2: stale patch `pay_owed_for_paper` -> `pay_background`; leak into `first_edition_worker` fixed by same.
- `test_worker_compose_telemetry` ×4: fake `compose` lacked `after_plan`; added.
- `test_plugin_parse_offload`: NOT a lane fix (correction, pass 2) — file and product unchanged from base; passes isolated at floor and tip (2 passed, 1.4-2.1 s); the baseline miss was a load flake on the 60 ms threshold. Count is 15 fixed fast reds + this flake.
- `test_reason_coverage` ×2: ghost allowlist `page_rows`, `placed_by_block`; removed.
- `test_the_suite_can_fail`: stale `page_ceiling`; now `migration_database`.
- `harness test_nightly_jobs`: docs said verify-full on final; updated to nightly ruling.
- `harness test_product_facts`: +4 facts in escape_scoring/impact_numbers; reworded, 96/145.
- `harness test_visibility_vitest_e2e`: needs `frontend/node_modules` (CI `npm ci`); passes 3.28 s; unchanged.

Slow 19 + error:
- `test_edition_read_path` ×11: removed stale `UPDATE profiles SET composer`; 4 weak ETag/304 (merge lost `http_caching.etag_body`); restored weak ETag/Vary/304, deleted local strong `_etag_body`.
- `test_edition_readable_404_db` ×2: /plan 200 for retired version; `edition_readable.py` guard on both plan routes.
- `test_picture_page_need` ×2: retry ran after_plan before request_key; `ComposeService.compose` returns prior edition first; `curated/10` -> `CURRENT_VERSION`.
- `test_edition_plan_stored_compat`: restored f18ecdb4f projection assertions (wire drops removed fields; judge row keeps).
- `test_onboarding_first_db`: stale `SELECT layout, composer`; now `name`/schedule/next_compose_at + `DEFAULT_PAPER_NAME`.
- `test_scheduler_db`: cascade from onboarding teardown; passes after fix.
- `test_source_plugin_add_db` / `media_db`: stale `pin_legacy_composer`; removed, textured covers, outlet line on item payload.
- `test_edition_plan_wire`: stale `curated/10` exposed by plan guard; `CURRENT_VERSION`.

## 4. Caveats
`git cowworktree` is `git coworktree`. Fresh-clone fast without npm ci has one false red (vitest). Fault drills D1/D2/D4 not run (brief scope: pytest fast+slow).
Brief premise corrected (pass 2): '`LAND_SUITE_WORKERS` override removed' has no diff in this lane — the knob exists identically at floor `8b4a44baa` and tip (pre-existing from land-suite-parallel), and this lane added no test-only env hook.

## 5. One deletion I believe in
Deleted duplicate lead-only walker in `picture_slice.py` and local strong `_etag_body` in `editions.py`.

## 6. Three lines for the next lane
- Fresh-clone backend proof needs `npm ci` in frontend for vitest e2e, as CI does.
- Never run two pytest suites concurrently here: plugin_parse_offload has a 60 ms threshold.
- `lane/backend-freshclone-7-reds-1` (d922ee52b) unlanded; fixes re-implemented at floor. This lane **supersedes** `lane/backend-freshclone-7-reds-1` (f05ec1bd6): its six shared files (`backend/app/services/picture_sizes.py`, `backend/app/services/picture_whole.py`, `backend/tests/source_plugin_support.py`, `backend/tests/test_source_plugin_add_db.py`, `backend/tests/test_source_plugin_add_media_db.py`, `backend/tests/test_worker_compose_telemetry.py`) are byte-identical to this lane's (`git diff --quiet` per file, pass 2); do NOT merge both.

## 7. Checks run
- Fresh-clone after: slow **811 passed, 45 skipped, 275.29 s, exit 0**; fast **5793 passed, 226 skipped, 856 deselected, 4 xfailed, 655.86 s, exit 0**.
- `make verify-changed BASE=8b4a44baa`: green 1854 passed/1 skipped, 164/879 files, static 15.3 s + tests 373.5 s = 393.9 s, peak 8723 MB (MEM=14000; guessed 4000 cap killed at ~4.2-9.6 GB).
- `check_sizes`: 23 files 0 over; `check_comments`: 0 unmarked; seam: no touches; `verify-static-delta`: PASS (new 0); log-lint: 0 red; tip-audit: 91/92 (lander receipt red).

## 8. Estimates (tagged)
- Fast fresh-clone 10.9-18.5 min; slow 4.6-7.7 min (evidenced: 655.86/1113.66 s, 275.29/464.34 s).
- Baseline reds vs handoff: 35 vs 16 named (evidenced: 16+19 names).

## 9. Review follow-ups and pass 2
- **Derived-pin ordering (fixed in pass 2)**: pass 1 refreshed `evidence/context-map.json` at `3cd24684f`, then edited `STATE.md` and this worklog at `eb8caebdb`, so the map was STALE at `22a024a07`; `make verify-changed BASE=8b4a44baa` exited 2 at the static stage, and `make sabotage` showed 66/69 with three lane-caused BASELINE RED rows (`verify-static-changed-target`, `doc-headings`, `context-map-check` — all gated by `make verify-static-changed BASE=HEAD`). Pass 2 makes `scripts/context_map.py --write` the last content step, commits, and re-runs verify-changed / `context_map.py --check` / verify-static-changed / sabotage / rederive / tip-audit / log-lint at the clean final sha. Guard already existed; the miss was sequencing, not a missing gate.
- **Supersedes** `lane/backend-freshclone-7-reds-1` (f05ec1bd6): its six shared files are byte-identical to this lane's (verified `git diff --quiet` per file in pass 2); do not merge both.
- **Gate-health follow-up (not fixed here)**: `make verify-changed` defaults to a guessed `MEM=4000` (`Makefile MEM ?= 4000` -> `scripts/tests_cmd.py`), which killed the lane's first run against measured peaks of 4.2-10.6 GB; the green run used `MEM=14000`. Owner: manager / gate owner; reversal: price MEM from the memory lake or record an owner ruling on the baseline cap (a later lane touching the cap owns the receipt).
- **Corrections recorded, not repeated**: `test_plugin_parse_offload` is a load flake only, file/product unchanged from base (see sec 3); the brief's `LAND_SUITE_WORKERS` override removal has no diff in this lane (see sec 4).

## 10. Tools I did not use, and why
- `make find` — not_used (brief named files; git grep faster)
- `make explain` — not_used
- `make cost` — not_used (bounded runs)
- `make verdict` — not_used (fresh-clone CI simulation was the ordered proof)
- `make lanes` — not_used
- `make verify-full` — not_run (only documented fresh-clone simulations)
