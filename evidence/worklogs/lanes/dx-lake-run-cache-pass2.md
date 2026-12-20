# dx-lake-run-cache-pass2 — work log

## LOG

```jsonl
{"t": "2026-12-20T02:28:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-20T02:30:00-05:00", "stamp": "observed", "cmd": "read AGENTS.md AGENT-SKILLS.md HANDOFF-CURRENT.md SWARM-BOARD.md review JSON docs/testing-visibility.md", "exit": 0, "why": "recon from owner files and the blocked review"}
{"t": "2026-12-20T02:31:00-05:00", "stamp": "observed", "cmd": "cd /private/tmp/wt-dxcache && git coworktree add -b lane/dx-lake-run-cache-1-pass2 /private/tmp/wt-dxcache2 665d6918d", "exit": 0, "why": "pass2 worktree from the blocked lane tip"}
{"t": "2026-12-20T02:37:00-05:00", "stamp": "observed", "cmd": ".venv/bin/python -m pytest harness/tests/test_visibility_run_cache.py scripts/tests/test_verify_changed_cache.py -q", "exit": 1, "why": "red-first: miss reasons unprinted, missing tests, provenance fixture rework"}
{"t": "2026-12-20T02:39:00-05:00", "stamp": "observed", "cmd": "edit run_cache.py verify_changed.py tests docs/adr/0199", "exit": 0, "why": "print every miss reason, exact lake diagnosis, production-ingest tests"}
{"t": "2026-12-20T02:41:00-05:00", "stamp": "observed", "cmd": ".venv/bin/python -m pytest harness/tests/test_visibility_run_cache.py scripts/tests/test_verify_changed_cache.py -q", "exit": 0, "why": "32 passed after exact skip/new nodeid reason split"}
{"t": "2026-12-20T02:42:00-05:00", "stamp": "observed", "cmd": ".venv/bin/python -m pytest harness/tests/test_visibility_run_cache.py scripts/tests/test_verify_changed_cache.py scripts/tests/test_verify_changed.py -q", "exit": 0, "why": "58 passed with the existing verify_changed owner tests"}
{"t": "2026-12-20T02:46:00-05:00", "stamp": "observed", "cmd": ".venv/bin/python scripts/adr_index.py --write && .venv/bin/python scripts/rederive.py && .venv/bin/python scripts/context_map.py --write", "exit": 0, "why": "record ADR-0199 and refresh derived pins"}
{"t": "2026-12-20T02:48:00-05:00", "stamp": "observed", "cmd": "make verify-static-changed BASE=665d6918d", "exit": 0, "why": "scoped linters, doc sweeps, context map, size and comment gates green"}
{"t": "2026-12-20T02:49:00-05:00", "stamp": "observed", "cmd": "make check-sizes-changed BASE=665d6918d && make check-comments && make log-lint", "exit": 0, "why": "4 changed files 0 over budget; comments under pins; log-lint 0 red"}
```

**Wall clock:** 2026-12-20T02:28:00-05:00 → 2026-12-20T02:50:00-05:00   **Commands:** 10   **Guarded seconds:** unknown
**Tip at start:** 665d6918d   **Tip at end:** branch `lane/dx-lake-run-cache-1-pass2` tip   **Files touched:** code, tests, ADR/docs, derived

## 1. Where I started, and why there
Read the pass1 review JSON and the pass1 lane diff from 665d6918d. The blocker was exact: `_cache_hit` returned None for a non-hit and discarded `Plan.reason`, so a dirty/missing-lake miss printed nothing and exited 1 in the reviewer's probe. The pass1 tests also hand-inserted DuckDB rows instead of driving production ingest, and had no tests for opt-out, all-or-nothing reuse, skip-in-green, collection error, dirty, missing lake or printed reasons.

## 2. The recon that paid, and the recon that did not
Paid: reading `lake_ingest.py`, `summary.py` and `runner_common.py` showed how a real run dir becomes `runs`/`git_snapshots`/`env_snapshots`/`test_results` rows and that `observe run` on a nested clean git repo can drive the whole chain. `lake.connect(read_only=True)` returns an in-memory schema for a missing file, which is why a missing lake was indistinguishable from an empty lake until `check` tests `lake.lake_path().is_file()`. Did not pay: hand-building DuckDB rows hid a fixture shape error (events without `local_sequence` are dropped by `load_events`) until the production-ingest fixture exposed it.

## 3. Decisions, and what decided them
- Print every miss reason in `_cache_hit`: `verify-changed: cache miss: <plan.reason>` plus an explicit opt-out reason for `TDTOBS_VERIFY_CACHE=0`; cache exceptions keep the existing `cache skipped` prefix with the exception text.
- `run_cache.check` now diagnoses the exact miss: missing lake, no git sha, dirty worktree, sha mismatch, env fingerprint mismatch, red/unknown run, red/skipped nodeid, missing file cache, new/uncached nodeid, collection failure/error/no nodeids. All-or-nothing is unchanged: any miss before collection returns `nodeids=0` and does not collect.
- Test provenance split: unit tests ingest fixture run dirs through the production `lake.ingest_run`; the end-to-end test runs real `observe run` + auto-ingest + production `head_state`/`current_env`/`collect_nodeids` in a nested clean git repo under `.cache`. This proves the production ingest/selection path, not just the SQL decision.
- Added ADR-0199 for the gated `docs/testing-visibility.md` behaviour-contract edit and linked it from the row.

## 4. Dead ends, with their price
First production-ingest fixture omitted `local_sequence` from events; `load_events` dropped every event as bad shape, so the first run produced zero `test_results` rows (one test run, about 0.5 s to see). Fixed by adding a single event helper with required keys. The first nested temp repo was made inside `.cache` without `pytest.ini`, so pytest found the outer pyproject root and recorded `.cache/.../tests/test_a.py`; adding `pytest.ini` makes the nodeid and file relative to the temp repo.

## 5. What I could not find
No way to make `collect_nodeids` avoid `uv run` in a temp repo outside the project; the end-to-end test therefore places its temp git repo under the ignored `.cache/` so production `uv run python -m pytest --collect-only` resolves the checkout's environment. A lake column recording a full nodeid manifest would remove that dependency and the collection cost. Real-lake sample hit timings from pass1 were not independently reproduced here (the shared `.cache` is absent in this worktree).

## 6. Where I waited
No lane waits ≥ 30 s; focused pytest runs took 13.9 s (32 tests) and 33.2 s (58 tests including existing verify_changed tests).

## 7. What I would delete, and what I would keep
Delete nothing in this pass; keep the production-ingest fixture shape and the end-to-end `observe run` test because they are the provenance proof. Keep the six-field env fingerprint without `extra`.

## 8. What I would tell the next lane, in three lines
A miss that does not print `Plan.reason` is silent; test `_cache_hit` with a real dirty plan, not just a stub. `lake.connect(read_only=True)` hides a missing lake behind an empty memory schema, so check `lake_path().is_file()` first. Events folded by production ingest must carry `local_sequence` and the other required keys.

## 9. Honest numbers
- Red-first run before code fix: 29 failed, 3 passed (evidenced: pytest output; the 3 passing were pre-existing cache-error/collect-returning and the end-to-end integration test).
- After fix: 32 passed in 13.89 s for the two new test files; 58 passed in 33.21 s including `scripts/tests/test_verify_changed.py` (evidenced: pytest output).
- End-to-end test: one real `observe run` (~0.5–1 s) + production collect of one file; asserts clean sha hit with 1 nodeid and dirty tree miss with `dirty` reason (evidenced: test).
- `make verify-static-changed BASE=665d6918d`: green for 4 changed python files (scoped linters, doc headings/freshness/vocab/citations, context map, check_sizes changed, comments 0 added since base) (evidenced: command exit 0).
- `make check-sizes-changed BASE=665d6918d`: 4 changed files, 0 over budget/ceiling (evidenced: command exit 0). `make check-comments`: all areas at/under pins. `make log-lint`: 0 red across 266 enforced logs. `harness.py check --fail-on-seam --base 665d6918d`: no seam touches; `adr_index --check`, `harness_docs`, `check_doc_citations`: green.
- No new lake schema or product behaviour.

## 10. Tools I did not use, and why
make cost — not_used; make verdict — not_run (no merge gate in a lane); make lanes — not_used (private worktree, single lane); make explain — not_used (brief named files).
