# dx-visibility-fixture-helper-1 — work log

**Wall clock:** 2026-12-20T03:28:00-05:00 → 2026-12-20T03:48:00-05:00   **Commands:** 14   **Guarded seconds:** unknown
**Tip at start:** 3a6023552 (stacked on lane/dx-lake-run-cache-1-pass2)   **Tip at end:** branch `lane/dx-visibility-fixture-helper-1-pass2` tip   **Files touched:** 1 shared test helper, 2 cache test modules, worklog/context map
**Pass 2:** `lane/dx-visibility-fixture-helper-1-pass2` atop `8c7784da7` (actual lane parent `3a6023552`) closes the review blocker and followups; no product behavior.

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
{"t": "2026-12-20T03:47:45-05:00", "stamp": "observed", "cmd": "pytest cache tests + verify_changed 64 passed; selector 18 passed; log-lint/sizes/comments/verify-static-delta green", "exit": 0, "why": "pass1 focused checks before worklog commit (gate claim below corrected)"}
{"t": "2026-12-20T03:52:00-05:00", "stamp": "observed", "cmd": "scripts/context_map.py --check; make verify-static-changed BASE=898b9f10f", "exit": 1, "why": "pass2 confirmed review blocker at 8c7784da7: context-map STALE (link_graph docs 715->716, orphan +1)"}
{"t": "2026-12-20T03:56:00-05:00", "stamp": "observed", "cmd": "pytest harness/tests/test_visibility_run_cache.py::test_shared_run_fixture_refuses_missing_visibility_home", "exit": 1, "why": "pass2 red-first: DID NOT RAISE RuntimeError before guard; green 0.06 s after guard"}
{"t": "2026-12-20T04:02:00-05:00", "stamp": "observed", "cmd": "pytest cache 39 passed 8.41 s pytest/8.71 s wall; combined 65 passed 13.50 s/13.84 s wall; selector 18 passed 16.97 s/17.28 s wall", "exit": 0, "why": "pass2 focused suites (counts +1 from new guard test)"}
```

## 1. Where I started, and why there
Read the cache pass2 friction in `docs/testing-visibility.md` / `evidence/worklogs/lanes/dx-lake-run-cache-pass2.md`: each new visibility test re-created a ~94-line synthetic run-dir writer and a manual nested git repo under `.cache`. I started from the two cache test modules and existing visibility helpers (`seedutil.py`, `selector_fixture.py`, `impact_fixture.py`, `test_visibility_progress.py`).

## 2. The recon that paid, and the recon that did not
Paid: `selector_fixture.py` already owned real-git-repo fixtures for visibility tests (`_git`, `_commit`, `ROOT`), so `nested_repo` reuses that seam; `seedutil.py` already owned named-column lake seeding but its recorded budget (84) refuses growth, so the run-dir/nested-repo helper lives beside the real-repo fixture instead. Did not pay: trying to grow `seedutil.py` directly (`check_sizes.py --write` refused 84 -> 256; moved helper rather than raising or compressing).

## 3. Decisions, and what decided them
- One shared helper in `harness/tests/selector_fixture.py`: `write_run(base, run_id, rows, sha, env, verdict, dirty)` writes real observe-format `manifest/snapshot/events/summary` files and calls production `lake.ingest_run`; `nested_repo(files, cache_root=None)` creates a committed git repo under the ignored `.cache` root and removes its own directory and empty parent on exit (including exceptions).
- Migrated both duplicate writers to thin wrappers (`_write_run`, `_record`) and the end-to-end test to `nested_repo`; kept all existing test bodies and real `observe run` e2e provenance. No fabricated lake rows.
- Tests cover helper observe-format + production-ingest rows, cleanup after failure, foreign cache entries preserved, parallel threads under shared `.cache`, and delegation to production ingest in both cache modules.
- Pass 2 adds the missing `VISIBILITY_HOME` guard to `write_run`: it refuses a missing or blank `VISIBILITY_HOME` with a clear error naming `monkeypatch.setenv("VISIBILITY_HOME", ...)` before creating a run dir or calling production ingest, and its docstring states the requirement. Red-first test: `test_shared_run_fixture_refuses_missing_visibility_home`.
- `docs/testing-visibility.md` not edited: gated docs process needs an ADR/owner confirmation for a contract page. Recorded suggestion (not applied because `docs/` is gated): when confirming ADR-0199, add `harness/tests/selector_fixture.py` to its references/note so cache tests' run-dir/nested-repo helper is documented.

## 4. Dead ends, with their price
`seedutil.py` budget refusal cost one command and a relocation (~5 min); `selector_fixture.py` was under its 700 ceiling with no recorded budget entry and already owns real git fixtures.

## 5. What I could not find
No docs/testing-visibility edit allowed without the gated process; no new framework needed. `write_run` now refuses unless `VISIBILITY_HOME` is set, so callers cannot accidentally ingest a synthetic run into the shared checkout lake; `nested_repo` still needs `.cache` under this checkout for `uv run` collection.

## 6. Where I waited
No lane waits over 30 s; two cache-file pytest runs shared machine load briefly (25 s while other lanes ran); pass 1 timing numbers were load-sensitive (see §9 for the clean pass 2 measurement).

## 7. What I would delete, and what I would keep
Keep both thin wrappers so existing cache test names/bodies stay unchanged; delete nothing else. Keep real `observe run` + auto-ingest e2e test and production-ingest spy tests.

## 8. What I would tell the next lane, in three lines
Use `selector_fixture.write_run` for synthetic cache run dirs (it folds through production `lake.ingest_run` and refuses unless `VISIBILITY_HOME` names the test runs dir) and `selector_fixture.nested_repo` for a committed nested repo under ignored `.cache`, passing `cache_root` for controlled temp tests. `seedutil.py` is pinned at 84 lines; do not grow it.

## 9. Honest numbers
- Red-first pass 1: 6 new helper/reuse tests failed on missing `selector_fixture.write_run`/`nested_repo` (pytest 6 failed, 32 deselected in 10.40 s); after helper/migration 38 passed.
- Red-first pass 2: `test_shared_run_fixture_refuses_missing_visibility_home` failed `DID NOT RAISE RuntimeError` in 0.14 s before the guard, passed in 0.06 s after it.
- Timing (load-sensitive): pass 1's exact base-vs-migrated numbers (13.05 s/13.72 s wall vs 13.72 s/14.47 s wall) were noisy and the reviewer did not reproduce them (32 original tests 9.45-15.55 s migrated vs 10.67-12.62 s base under shared load); no setup regression was observed, and no exact delta is claimed. Clean pass 2 measurement: cache 39 tests 8.41 s pytest / 8.71 s wall; combined 65 tests 13.50 s pytest / 13.84 s wall; selector 18 tests 16.97 s / 17.28 s wall.
- Lines: cache test modules were 376+442=818 lines at parent 3a6023552, 403+396=799 (-19) at 8c7784da7, and 424+396=820 (+2 vs parent) in pass 2 after the 21-line guard test. Duplicate run-dir writers were 93+94=187 lines; shared helper functions `write_run`+`nested_repo` were 94+28=122 lines at 8c7784da7 and 104+28=132 lines in pass 2; thin wrappers are 19+19=38 lines (not 30). `harness/tests/selector_fixture.py` 233 -> 366 at 8c7784da7, 377 in pass 2 (under 700 ceiling; no budget entry). Inline e2e nested-repo setup (~36 lines in test) -> one `nested_repo` call.
- Scope/base: `BASE=898b9f10f` is not an ancestor of this lane (`git merge-base 898b9f10f 8c7784da7` = `9b62c56b`; 898b9f10f has 7 land-79 commits not in this lane). The two-dot static scope against 898b9f10f selects 18 changed Python files, 12 of them backend files from land-79 reversed. The lane's actual parent is `3a6023552`, and its own 3 Python files against that parent are `harness/tests/selector_fixture.py`, `harness/tests/test_visibility_run_cache.py`, and `scripts/tests/test_verify_changed_cache.py` (plus this worklog and context map).
- Gate correction: at tip `8c7784da7`, `make verify-static-changed BASE=898b9f10f` was RED exit 1 on `context-map: STALE` (link_graph documents 715->716, orphan_docs 561->562) because the worklog was committed without regenerating `evidence/context-map.json`; the pass 1 green claim described the pre-worklog tree, not that tip. Pass 2 edits this worklog, then runs `scripts/context_map.py --write` after the final tracked worklog edit, commits the map last, and reruns the gate at the final clean tip (green). Final focused suites: cache 39, combined 65, selector 18 passed. Pass 2 gates at final clean tip: `verify-static-changed BASE=898b9f10f` green (18 changed Python files; ruff/format/pyrefly 0 errors, comments 0 unmarked added, sizes 0 over budget, context map green), `verify-static-delta BASE=898b9f10f` PASS 0 introduced, `log-lint` 0 red, `check-sizes-changed BASE=898b9f10f` 0 over budget/ceiling, `check-comments` all areas at/under pins.
- No product behavior, schema, or framework changes; no comments added.

## 10. Tools I did not use, and why
make explain — not_used; make cost — not_used; make verdict — not_run (lane work); make lanes — not_used (private worktree).
