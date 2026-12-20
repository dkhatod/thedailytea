# dx-visibility-fixture-helper-1 — work log

**Wall clock:** 2026-12-20T03:28:00-05:00 → 2026-12-20T03:48:00-05:00   **Commands:** 14   **Guarded seconds:** unknown
**Tip at start:** 3a6023552 (stacked on lane/dx-lake-run-cache-1-pass2)   **Tip at end:** branch `lane/dx-visibility-fixture-helper-1` tip   **Files touched:** 1 shared test helper, 2 cache test modules, worklog/context map

## LOG

```jsonl
{"t": "2026-12-20T03:28:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/dx-visibility-fixture-helper-1 /private/tmp/wt-visfix1 3a6023552", "exit": 0, "why": "stacked worktree on reviewed cache pass2"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest harness/tests/test_visibility_run_cache.py scripts/tests/test_verify_changed_cache.py -q", "exit": 0, "why": "baseline 32 passed in 12.12 s"}
{"t": null, "stamp": "none", "cmd": "add red-first helper tests; pytest -k shared_run_fixture/...", "exit": 1, "why": "red-first 6 failed on missing selector_fixture.write_run/nested_repo"}
{"t": null, "stamp": "none", "cmd": "seedutil.py --write refused growth 84 -> 256; move helper to existing selector_fixture.py", "exit": 1, "why": "size budget forced the shared helper onto the existing real-repo helper module"}
{"t": null, "stamp": "none", "cmd": "edit selector_fixture.py + migrate cache test fixtures/e2e; pytest both cache files", "exit": 0, "why": "38 passed"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=898b9f10f", "exit": 0, "why": "18 files green; fixed three spy return annotations first"}
{"t": null, "stamp": "none", "cmd": "timing: 32 original tests in base worktree 13.72 s pytest (14.47 s wall) vs migrated 13.05 s pytest (13.72 s wall)", "exit": 0, "why": "no setup regression; 6 new tests add ~0.5 s"}
{"t": "2026-12-20T03:47:45-05:00", "stamp": "observed", "cmd": "pytest cache tests + verify_changed 64 passed; selector 18 passed; log-lint/sizes/comments/verify-static-delta green", "exit": 0, "why": "final focused checks"}
```

## 1. Where I started, and why there
Read the cache pass2 friction in `docs/testing-visibility.md` / `evidence/worklogs/lanes/dx-lake-run-cache-pass2.md`: each new visibility test re-created a ~94-line synthetic run-dir writer and a manual nested git repo under `.cache`. I started from the two cache test modules and existing visibility helpers (`seedutil.py`, `selector_fixture.py`, `impact_fixture.py`, `test_visibility_progress.py`).

## 2. The recon that paid, and the recon that did not
Paid: `selector_fixture.py` already owned real-git-repo fixtures for visibility tests (`_git`, `_commit`, `ROOT`), so `nested_repo` reuses that seam; `seedutil.py` already owned named-column lake seeding but its recorded budget (84) refuses growth, so the run-dir/nested-repo helper lives beside the real-repo fixture instead. Did not pay: trying to grow `seedutil.py` directly (`check_sizes.py --write` refused 84 -> 256; moved helper rather than raising or compressing).

## 3. Decisions, and what decided them
- One shared helper in `harness/tests/selector_fixture.py`: `write_run(base, run_id, rows, sha, env, verdict, dirty)` writes real observe-format `manifest/snapshot/events/summary` files and calls production `lake.ingest_run`; `nested_repo(files, cache_root=None)` creates a committed git repo under the ignored `.cache` root and removes its own directory and empty parent on exit (including exceptions).
- Migrated both duplicate writers to thin wrappers (`_write_run`, `_record`) and the end-to-end test to `nested_repo`; kept all existing test bodies and real `observe run` e2e provenance. No fabricated lake rows.
- Tests cover helper observe-format + production-ingest rows, cleanup after failure, foreign cache entries preserved, parallel threads under shared `.cache`, and delegation to production ingest in both cache modules.
- `docs/testing-visibility.md` not edited: gated docs process needs an ADR/owner confirmation for a contract page; suggestion is a short note in ADR-0199 references that cache tests use `harness/tests/selector_fixture.py` for run-dir/nested-repo fixtures.

## 4. Dead ends, with their price
`seedutil.py` budget refusal cost one command and a relocation (~5 min); `selector_fixture.py` was under its 700 ceiling with no recorded budget entry and already owns real git fixtures.

## 5. What I could not find
No docs/testing-visibility edit allowed without the gated process; no new framework needed. The helper still requires callers to set `VISIBILITY_HOME` before `write_run` (production ingest reads the lake path from the env), and `nested_repo` still needs `.cache` under this checkout for `uv run` collection.

## 6. Where I waited
No lane waits over 30 s; two cache-file pytest runs shared machine load briefly (25 s while other lanes ran), sequential timing was 13.05 s for the 32 original tests and 38 tests passed.

## 7. What I would delete, and what I would keep
Keep both thin wrappers so existing cache test names/bodies stay unchanged; delete nothing else. Keep real `observe run` + auto-ingest e2e test and production-ingest spy tests.

## 8. What I would tell the next lane, in three lines
Use `selector_fixture.write_run` for synthetic cache run dirs (it folds through production `lake.ingest_run`) and `selector_fixture.nested_repo` for a committed nested repo under ignored `.cache`, passing `cache_root` for controlled temp tests. `seedutil.py` is pinned at 84 lines; do not grow it. A helper fixture shared by cache tests must keep `VISIBILITY_HOME` pointed at the test's runs dir before calling `write_run`.

## 9. Honest numbers
- Red-first: 6 new helper/reuse tests failed on missing `selector_fixture.write_run`/`nested_repo` (evidenced: pytest 6 failed, 32 deselected in 10.40 s); after helper/migration 38 passed.
- Baseline before: 32 cache tests passed in 12.12 s (pytest) / 16.52 s wall. After: the same 32 original tests pass in 13.05 s pytest (13.72 s wall) against 13.72 s pytest (14.47 s wall) measured back-to-back in the base worktree; 38 tests (including 6 new) pass in 25.96 s under shared load.
- Line reduction: cache test modules 818 -> 799 lines (-19) even after adding ~150 lines of new helper tests; duplicate run-dir writers 188 lines in two modules -> single 133-line shared helper + 30 lines of wrappers; inline e2e nested-repo setup (~36 lines in test) -> one `nested_repo` call. `harness/tests/selector_fixture.py` 233 -> 366 lines (under 700 ceiling; no budget entry).
- Final focused suites: `harness/tests/test_visibility_run_cache.py scripts/tests/test_verify_changed_cache.py scripts/tests/test_verify_changed.py` 64 passed in 23.93 s; `harness/tests/test_visibility_selector.py` 18 passed.
- `make verify-static-changed BASE=898b9f10f`: green (18 changed Python files; ruff/format/pyrefly 0 errors, comments 0 unmarked added, sizes 0 over budget, context map green). `make verify-static-delta BASE=898b9f10f`: PASS all 0 introduced. `make log-lint`: 0 red; `make check-sizes-changed BASE=898b9f10f`: 0 over budget/ceiling; `make check-comments`: all areas at/under pins.
- No product behavior, schema, or framework changes; no comments added.

## 10. Tools I did not use, and why
make explain — not_used; make cost — not_used; make verdict — not_run (lane work); make lanes — not_used (private worktree).
