# dx-lake-run-cache-1 — work log

**Wall clock:** 2026-12-20T02:01:30-05:00 → 2026-12-20T02:45:00-05:00   **Commands:** 12   **Guarded seconds:** unknown
**Tip at start:** 9b62c56b7   **Tip at end:** 665d6918d   **Files touched:** 4 code + 11 docs/map/log/derived

**Pass2 correction:** `review-dx-lake-run-cache-1` found the miss reasons dropped and test provenance fabricated; pass2 fixes both and records the corrected state in `dx-lake-run-cache-pass2.md`. This file's tip/counts are corrected here.

## LOG

```jsonl
{"t": "2026-12-20T02:01:30-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git status && git log --oneline -3", "exit": 0, "why": "confirm base 9b62c56b7 and clean lane"}
{"t": null, "stamp": "none", "cmd": "read verify_changed.py verify_selection.py escape_scoring.py schema.py", "exit": 0, "why": "find existing lake columns and selection join"}
{"t": null, "stamp": "none", "cmd": "uv run python -m pytest harness/tests/test_visibility_run_cache.py scripts/tests/test_verify_changed_cache.py -q", "exit": 2, "why": "red-first: run_cache module absent"}
{"t": null, "stamp": "none", "cmd": "git commit -m 'wip(lane): red-first lake run-cache tests'", "exit": 0, "why": "commit red tests within 10 min"}
{"t": null, "stamp": "none", "cmd": "uv run ruff format && ruff check changed files", "exit": 0, "why": "style and S608 noqa"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/verify_changed.py --base 9b62c56b7 (full)", "exit": 2, "why": "static green; selected tests 409 passed, 8 failed on stale derived pins/walls"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/verify_changed.py --base 9b62c56b7", "exit": 1, "why": "first static red: pyrefly object attrs, then doc freshness/context-map, then comment marker"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/context_map.py --write", "exit": 0, "why": "context map stale after new harness/bin module"}
{"t": null, "stamp": "none", "cmd": "mutation: ignore env fingerprint; pytest test_different_env_reruns_without_collecting", "exit": 1, "why": "proved env fingerprint guard is load-bearing; reverted"}
{"t": null, "stamp": "none", "cmd": "mutation: _cache_hit returns None; pytest test_a_cached_green_selection_skips_the_pytest_child", "exit": 1, "why": "proved reuse wiring is load-bearing; reverted"}
{"t": null, "stamp": "none", "cmd": "read-only lake sample: run_cache.check on historical (sha, env) duplicate runs", "exit": 0, "why": "sample hit: 2 files 33 nodeids, prior 57.4 s / 226.9 s ms measured; collect-only 0.66 s"}
{"t": null, "stamp": "none", "cmd": "make lane-start LANE=dx-lake-run-cache-1", "exit": 0, "why": "aligned worklog header"}
```

## 1. Where I started, and why there
Read the brief and plan #1; started at `scripts/verify_changed.py`, `harness/bin/tdt_test_visibility/verify_selection.py`, `escape_scoring.py`, `schema.py`. The lake already carried every needed column (`runs`, `git_snapshots`, `env_snapshots`, `test_results`); only the reuse decision was missing.

## 2. The recon that paid, and the recon that did not
Paid: reading `verify_changed` showed selection is file-level while `selection_runs` stores file paths; `test_results` stores nodeids, so exact nodeid matching requires current collection. `env_snapshots.extra` carries hostname/cwd (per-run path) and must stay out of the env fingerprint; `parameters`/python/pillow/platform/corpus/model are the stable env facts. Reading `reports_sql/selection.py` showed a cached hit records a `sel-…` row (not measured), while the shadow row is separate, so escape scoring stays untouched.
Did not pay: a first sample over all files of the latest run missed because private-material skips are not green; narrowing to passed files gave true hit samples (57.4 s / 226.9 s prior ms).

## 3. Decisions, and what decided them
- Cache only the selected python stage (not whole-suite fallback or frontend): those are the only runs with comparable nodeid `test_results` joining the selection; reversed in one function.
- All-or-nothing per selected stage: every file's every currently collected nodeid must be green at exact (clean sha, env fingerprint) and no nodeid may have a red/skip at that key; no partial plan/telemetry split.
- Fingerprint = digest of env_snapshots' six env fields; exclude `extra` (cwd/hostname would never match across worktrees). Never bare sha.
- Pass1 intended missing lake, dirty tree, collection failure, or cache exception to rerun and print the reason; in pass1 `_cache_hit` discarded `Plan.reason` and printed nothing for a miss, so pass2 prints every miss reason and never alters the gate exit code.

## 4. Dead ends, with their price
Private skips in a real run's file list made all-or-nothing miss; cost one query (~1 s). First sample selection picked all 10 files and missed. No architectural dead end; no schema change needed.

## 5. What I could not find
No cheap way to know the current nodeid set without `pytest --collect-only`; measured 0.66 s on one small file, but selected many-file collection cost is not yet measured on the real slow selection. A lake column recording a full-file nodeid manifest would remove collection; not added (no schema change in this slice). No `make escape-rate` judged rate exists in the shared lake (all recent landings NOT MEASURED: no land-suite truth run at their sha), so "unchanged" is verified by code path + shadow-row test, not a numeric delta.

## 6. Where I waited
`make lane-start` waited 83 s for capacity (other lanes held 5/5 cpu); full `verify_changed` also contended for capacity while running its selected test set.

## 7. What I would delete, and what I would keep
Delete: per-run `TDTOBS_VERIFY_CACHE` env? No — keep opt-out, it is the mutation lever. Keep: exact env fingerprint over the six fields; it caught the cwd/hostname trap.

## 8. What I would tell the next lane, in three lines
Fingerprint `env_snapshots` without `extra` (hostname/cwd differ across worktrees) or every cache key misses. A dirty tree must miss: `git status --porcelain` includes untracked files and the snapshot did too. Run `scripts/rederive.py`/walls refresh at land for derived pins (`context-map.json`, `tip_stamps.json`).

## 9. Honest numbers
- Sample cache hit on real lake duplicate (sha 48f43e835575): 2 files, 33 nodeids, prior measured 57,389.3 ms (evidenced in pass1: shared-lake `test_results` sum; not re-measured in pass2 — the shared `.cache` is absent here).
- Second sample (sha 70811c83d3ba): 2 files, 49 nodeids, prior 226,931.9 ms (evidenced in pass1: same query; not re-measured).
- `pytest --collect-only` one small file: 0.66 s (evidenced: timed command).
- Red-first tests: 14 new tests pass; 40 with existing verify_changed tests; mutation proofs fail/revert green (evidenced: pytest output).
- Full `verify_changed --base 9b62c56b7`: static green for 4 files; pass1 reported 409 passed, 8 failed in 328.1 s. The current `--plan` names 36 test files (the pass1 header's 33 was stale). After `scripts/rederive.py` + commit `baad78d0c`, `test_size_pins` + `test_land_precheck` + `test_projection_census` are 12/12 green; the remaining 6 failures are stale wall stamps (`test_tip_audit` ×4, `test_wall_signal` ×2) needing `make walls-refresh`/rederive at land (383.8 s measured refresh, plan #7 owner) — not cache logic.

## 10. Tools I did not use, and why
make explain — not_used (brief named files); make cost — not_used; make verdict — not_run (no merge gate in a lane); make lanes — not_used (single lane); none needed inside the kit — used read-only lake SQL directly because no report answers a cache-hit query (plan #8 gap).
