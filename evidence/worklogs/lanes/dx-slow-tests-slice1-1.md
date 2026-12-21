# dx-slow-tests-slice1-1 — work log

**Wall clock:** 2026-12-20T04:09:00Z → 2026-12-20T09:35:00Z (~5h26m)   **Commands:** 30+   **Guarded seconds:** 87 s candidate focused tests + 79 s base focused tests + paired direct timing
**Tip at start:** 392819c821cc5ead20ee623d0cd764f3f68897b9   **Tip at end:** (this commit)   **Files touched:** 4 (scripts/view.py, scripts/tests/test_view.py, worklog, context-map)

## LOG

```jsonl
{"t": "2026-12-20T04:09:00Z", "stamp": "observed", "cmd": "git coworktree add /private/tmp/wt-viewwalls1 -b lane/dx-slow-tests-slice1-1 392819c82 && uv run python scripts/lanes.py --claim scripts/view.py scripts/tests/test_view.py --lane dx-slow-tests-slice1-1", "exit": 0, "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git merge-base --is-ancestor 898b9f10f land/land-79; echo $?; git merge-base --is-ancestor 3a6023552 land/land-79; echo $?; git merge-base --is-ancestor f4a697374 land/land-79; echo $?", "exit": 0, "why": "preflight ancestry: 898b9f10f ancestor 0; cache 3a6023552 and timeout f4a697374 ancestors 1"}
{"t": null, "stamp": "none", "cmd": "uv run python harness/bin/observe sql ... (runs, selection_runs, receipts.jsonl read-only)", "exit": 0, "why": "preflight lake cutoff 2026-12-20T07:06:58Z, selection max 2026-12-20T08:51:11Z, exact 392819c82 coverage 0/0 -> unknown; receipts 1690 Dec17+, 124=40, 137=18, wait p95 66s, peak p95 1991MB max 12994MB"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python scripts/view.py walls --json > /tmp/walls_base.json; echo exit=$?; shasum -a 256 /tmp/walls_base.json", "exit": 1, "why": "frozen base baseline JSON 443 bytes sha 14db84b717c5d5e37450d50af0e79648bc582434859e98c37b4d57a886ad009e, 4 rows, suite red both trees"}
{"t": null, "stamp": "none", "cmd": "profile baseline: view.main walls --json audits count; _audit() median; spawn walls --json median; spawn import view", "exit": 0, "why": "2 audits in baseline, A=4028.5 ms, direct baseline 9225.4 ms, import 64.6 ms; A fraction 43.7% >=25% -> target >=25% direct saving"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_view.py -q -k 'walls_json or real_corrupt_certificate'", "exit": 1, "why": "TDD red-first: 2 failed, 2 passed, 41.49s (wrong exit 0 vs 1 with all rows ok; 2 audits vs 1); earlier probe 3 failed 1 passed 38.08s fixed probe expectation"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest scripts/tests/test_view.py -q -k 'walls_json or real_corrupt_certificate'", "exit": 0, "why": "TDD green: 4 passed, 34 deselected, 37.64s"}
{"t": null, "stamp": "none", "cmd": "git add scripts/view.py scripts/tests/test_view.py && git commit -m 'fix(view): walls --json reads one audit for rows and verdict'", "exit": 0, "why": "candidate commit 7edb3c5dae6289f654ad5c320b5769b879ecf90d"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_TESTS_OBSERVE=verify-changed make tests FILES='scripts/tests/test_view.py scripts/tests/test_view_failures.py scripts/tests/test_view_claims.py' (base 392819c82)", "exit": 0, "why": "base 48 passed, 1 skipped, 79 s, exit 0; lake ingest schema error is a recorded limitation"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_TESTS_OBSERVE=verify-changed make tests FILES='scripts/tests/test_view.py scripts/tests/test_view_failures.py scripts/tests/test_view_claims.py' (candidate 7edb3c5)", "exit": 0, "why": "candidate 51 passed, 1 skipped, 87 s, exit 0 (+3 new tests, same skip)"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python /tmp/walls_timing.py", "exit": 0, "why": "paired direct timing: stable warm 6 pairs saving median 45.38% (A 7.9397s, B 4.3584s), corrupt cert 5 pairs 44.76% (A 7.6675s, B 4.2165s); all bytes sha 14db84.../31e68f... and exit 1 identical"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python /tmp/view_parity.py", "exit": 0, "why": "parity: census/claims all modes identical; failures brief/json identical, full/map only HEAD sha text differs; walls human view==tip_audit each tree, JSON identical 443B/exit"}
```

## Reframe + Ambition

The problem is a **snapshot** inconsistency, not just a slow CLI: `view walls --json` called `query` then `verdict`, each of which ran `_audit()`, so one answer could print rows from one read and exit with a verdict from another; the duplicate read is real work inside one invocation, not a second invocation. Ambition chose Altitude (trustworthy answer, no lost check/refusal/byte) and Depth (raw CLI timing + independent owner parity + red-first changing-input proof), skipped Speed as a goal and skipped Range. Outside judges are the TDD changing-input tests, paired direct process timing, independent `tip_audit.py`/subprocess JSONL parity, and observed focused tests at both revisions. Rewritten brief: make one invocation return rows and exit from one invocation-local audit without changing flags, public bytes, query/verdict checks, or adding a global memo/framework.

## 1. Preflight and baseline

- Base verified: current `land/land-79` = `392819c821cc5ead20ee623d0cd764f3f68897b9`; `898b9f10f` is its ancestor (exit 0). Cache pass2 `3a6023552` (ADR-0199 accepted on its branch) and timeout `f4a697374` are **not** ancestors of `land/land-79` (merge-base --is-ancestor exit 1); cache status/integration unresolved, so no cache work or dependency was assumed. `make lane-finish` helper is absent at this base (`harness/devx/lane_finish.py` exit 128), so manual worklog -> context_map last -> static gate used.
- Lake/guard preflight (read-only, UTC): runs max started 2026-12-20T07:06:21Z, max finished 07:06:58Z, 3499 rows; selection_runs max created 2026-12-20T08:51:11Z, 1401 rows since Dec 17; p50/p90 files 1/18, p50/p90 nodes 3/164, max 414 files/10368 nodes. Recent verify-changed runs (Dec 19+): green 41, killed 17, indeterminate 8, red 7, unknown 3. Exact tip coverage for 392819c82 is **0 selections and 0 runs -> unknown**, so paired baseline collection was done in this proof lane rather than substituting historical numbers. Guard receipts Dec17+ at 09:30 (through 09:26:33Z): 1690 rows; exit 0 1212, 1 383, 124 40 (median 602.5 s), 137 18 (median 349.5 s); wait p95 66 s/median 0; peak p95 1991 MB/max 12994 MB. Recorded limitation: the observer's lake ingest failed during these runs with `BinderException: table "runs" has 18 columns but 11 values were supplied`, so new run rows were not readable back from the lake; run dirs/receipts still recorded by observer.
- Baseline JSON definition (no committed walls JSON baseline exists): pre-change stdout of `python scripts/view.py walls --json` on the frozen clean `392819c82` tree is the 4-line 443-byte JSONL with SHA-256 `14db84b717c5d5e37450d50af0e79648bc582434859e98c37b4d57a886ad009e`, exit 1 (suite check already stale at base; four wall rows ok/green). No new baseline file was committed.
- Pre-edit profile (uninstrumented direct pairs): baseline `view.main(['walls','--json'])` read `_audit()` **twice** (443 bytes, exit 1); in-process `_audit()` median **4028.5 ms** (run_checks 3899.9 ms + certs 114.3 ms); direct spawn-to-exit `view walls --json` median **9225.4 ms** (9301.7/9149.0); import-only spawn median **64.6 ms**. One audit is **43.7%** of baseline invocation (>=25%), so predeclared target was **>=25% median paired direct saving**.

## 2. Change and TDD evidence

- Mechanism stated before edit: a private tuple subclass `_AnsweredRows` carries the rows plus the exit `code` from one audit; `_walls_answer` runs `_audit()` once and builds both rows and `_audit_code(audit)`; `page(view, 'json')` uses `rows.code` when the query result carries it, otherwise keeps the existing `view.verdict(root)` path. No View field/signature change, no global memo, no name switch, no public flag change, and `query`/`verdict` callables and tests remain intact.
- Red-first test: `.venv/bin/python -m pytest scripts/tests/test_view.py -q -k "walls_json or real_corrupt_certificate"` failed before code: **2 failed, 2 passed, 41.49s**. Failed for the intended reasons: successive red-ground-truth audit with **all wall rows ok** and a red `reachability` finding returned exit **0** instead of **1** and read twice; unchecked staleness read twice instead of once. (An earlier version of the corrupt-cert parity probe had a wrong in-process expectation and was corrected on the same red cycle; final red is the 2/2 above.)
- Green after minimal production change: same command **4 passed, 34 deselected, 37.64s**.
- Observed focused proof both revisions, same three files: base `392819c82` **48 passed, 1 skipped, 79 s, exit 0**; candidate `7edb3c5` **51 passed, 1 skipped, 87 s, exit 0** (+3 new tests, same skip; no lost tests). `test_view_claims.py` included in both observed runs.
- Parity on frozen inputs: `census` and `claims` complete stdout/stderr/exit identical in all four modes; `failures` brief/json identical and full/map differ only in the expected HEAD short sha text (`392819c82` vs `7edb3c5da`); `walls` human brief/full/map equals `tip_audit.py` byte-for-byte and exit within each tree; `walls --json` is identical 443 bytes/SHA `14db84...`/exit 1 across base and candidate and equals independent `tip_audit` audit rows; real corrupt-certificate test compares JSONL to independent `tip_audit` subprocess (435 bytes, SHA `31e68ffb...`, exit 1 both).

## 3. Performance result

Primary cohort predeclared: stable warm clean trees (base `392819c82` vs candidate `7edb3c5` differing only by slice1 files), same interpreter/env/cwd shape, fresh certificates, complete spawn-to-exit including imports and drained pipes, alternating AB/BA pairs; no pooled speedup.

- **Stable warm (6 pairs):** raw A/B seconds: 7.8749/4.3010, 7.9438/4.3388, 8.1829/4.3779, 7.9356/4.4079, 8.0541/4.3164, 7.8372/4.3904. A median **7.9397 s** (range 7.8372–8.1829), B median **4.3584 s** (range 4.3010–4.4079), median paired saving **45.38%** (range 43.98–46.50%); **target >=25% met**.
- **Corrupt-certificate cohort (5 pairs, separate, no pooling):** raw A/B: 7.6333/4.2165, 7.8833/4.2060, 7.6032/4.6658, 7.6899/4.1390, 7.6675/4.7517. A median **7.6675 s**, B median **4.2165 s**, median paired saving **44.76%** (range 38.03–46.65%). All pairs had identical stdout SHA and exit (443 B/14db84... stable; 435 B/31e68f... corrupt; exit 1, stderr empty). Cold-OS-cache cohort was not separately claimed; startup/import measured 64.6 ms and is not pooled.
- **Secondary node control (cannot veto):** baseline in-process `view.main` audits **2 -> 1**; observed three-file test time base 79 s (49 collected) -> candidate 87 s (52 collected, +3 tests); not a 25% gate. Focused candidate run remains green with no new failures.

## 4. Gates and verification

- `make verify-static-changed BASE=392819c82` (actual branch base; 898b9f10f ancestor caveat verified): **green for 2 files**, 20 primitive tests 3.76s, ruff/format/pyrefly 0 errors, doc-headings/freshness/vocab/citations/context-map green, vulture skipped (no backend/app), import-contracts skipped not passed; `check_comments.py --changed 392819c82` **0 unmarked comments**; `check_sizes.py --changed 392819c82` **2 changed files, 0 over budget, 0 over ceiling**.
- Gate receipts: `make verify-static-delta BASE=392819c82` **PASS 0 introduced / 0 pre-existing / 0 fixed** (ruff/format/pyrefly/sizes); `uv run harness/bin/harness.py check --fail-on-seam --base 392819c82` **no seam touches**; both declared derived-edge tests `scripts/tests/test_projection_quotes.py` and `scripts/tests/test_land_train_derived_docs.py` **26 passed in 74.19s**; `uv run python scripts/context_map.py --write` wrote the map and `--check` included in static green; `make verdict BASE=392819c82` **exit 2 UNKNOWN**: no lake run measured content equal to the candidate HEAD, `scripts/view.py` 0 of 7 owner tests executed in lake, 47 gates named not run (expected from the recorded run ingest schema error + unknown exact-tip coverage); `worklog_lint` own log **green** (one pre-existing red `land-79-lander-r4.md` also present at base 392819c82, untouched).
- Rollback: revert only candidate commit 7edb3c5 (restore prior table path) if stale cross-call state, wrong status, changed stable bytes, weakened control, missed neighbor or confirmed regression; failing changing-input reproduction stays as evidence and double-read defect reopens; no cache/timeout workaround.

## 5. Cleanup, limits, friction

- **Temp/scratch cleanup:** removed own timed base worktree `/private/tmp/wt-view-base` and all own `/tmp` timing/parity scripts and `/tmp/walls_base.json`; lane worktree `/private/tmp/wt-viewwalls1` kept clean and claim recorded; no old worktrees/storage deleted.
- **Limits:** no merge/push; no full suite/verify-full; slice2-7 untouched; no cache/shard/timeout changes; lake new-run ingest schema error prevented read-back of this lane's observed runs; exact-tip baseline was unknown at dispatch, so paired direct proof supplied the timing baseline as planned; cold cohort not separately claimed; base/failure full page HEAD text difference expected.
- **Friction (one):** observer lake ingest failed with `table "runs" has 18 columns but 11 values were supplied` on every observed run -> the green focused run cannot be joined from the lake at its run id, costing an unreadable proof row despite valid run/receipt files -> smallest fix: align `lake_ingest` insert column list/migration with the lake's current `runs` schema (or refuse/skip cleanly with one named line).

## 6. What I would tell the next lane

1. For slice1, one invocation-local answered-rows object preserves `View` shape and all `query`/`verdict` checks; do not derive walls exit from row states because red non-wall checks (`reachability`, `suite`) and unchecked staleness must still red with every row ok.
2. Wall rows from base/candidate clean trees are byte-identical; the only cross-tree human-page difference is HEAD sha in the header.
3. A base CLI `walls --json` already exits 1 at `392819c82` because `suite_green` is stale; compare bytes/status per tree and expect that state, do not mistake it for a green baseline.

## 10. Tools I did not use, and why

- `make lanes`: `not_used` — claimed via `scripts/lanes.py` directly; advisory claim recorded for scripts/view.py and scripts/tests/test_view.py.
- `make explain`: `not_used` — slice1 contract read from `docs/projection-layer-design.md` §5 and code.
- `make cost`: `not_used` — timing was paired direct subprocess measurement, not cost estimation.
- `make verdict`: `not_used` — no merge gate decision in this lane; lake exact-tip coverage is recorded as unknown; final check output recorded in gate receipt.
