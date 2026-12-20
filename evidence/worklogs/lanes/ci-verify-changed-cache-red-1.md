# ci-verify-changed-cache-red-1 — work log

**Wall clock:** 2026-12-20T15:46:53-05:00 → 2026-12-20T16:00:00-05:00   **Commands:** 8   **Guarded seconds:** unknown
**Tip at start:** ca620d3ca (land/land-79, origin/land/final5 r9)   **Tip at end:** branch `lane/ci-verify-changed-cache-red-1` commit on top of ca620d3ca   **Files touched:** 3

## LOG

```jsonl
{"t": "2026-12-20T15:46:53-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/ci-verify-changed-cache-red-1 /private/tmp/wt-ci-red ca620d3ca", "exit": 0, "why": "worktree at the pushed land/land-79 tip ca620d3ca"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_verify_changed_cache.py scripts/tests/test_verify_changed_selection.py -q", "exit": 0, "why": "base focused run green locally: 33 passed in 42.71s"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_OWNER_TESTS_CAP=1200 uv run pytest scripts/tests/test_verify_changed_cache.py scripts/tests/test_verify_changed_selection.py -q", "exit": 1, "why": "reproduced CI red: 14 failed, 19 passed in 49.23s; land_check listed 10 because red_nodeids caps at RED_TAIL"}
{"t": null, "stamp": "none", "cmd": "edit scripts/tests/test_verify_changed_cache.py scripts/tests/test_verify_changed_selection.py", "exit": 0, "why": "added autouse fixture clearing land-check's TDTOBS_OWNER_TESTS_CAP ambient transport"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_OWNER_TESTS_CAP=1200 uv run pytest scripts/tests/test_verify_changed_cache.py scripts/tests/test_verify_changed_selection.py -q", "exit": 0, "why": "same cap-env command green after fix: 33 passed in 39.43s"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_OWNER_TESTS_CAP=1200 uv run pytest scripts/tests/test_verify_changed.py scripts/tests/test_verify_changed_cache.py scripts/tests/test_verify_changed_selection.py scripts/tests/test_selection_lake_write.py scripts/tests/test_land_check_workers.py harness/tests/test_visibility_run_cache.py harness/tests/test_visibility_lake_catchup.py harness/tests/test_visibility_lake.py -q", "exit": 0, "why": "focused verify-changed/lake neighbors green under cap env: 130 passed in 56.71s"}
{"t": null, "stamp": "none", "cmd": "make lane-finish LANE=ci-verify-changed-cache-red-1 BASE=ca620d3ca", "exit": 2, "why": "derived-pins/context-map-write/verify-static-changed/context-map-check exit 0; log-lint exit 1 pre-existing land-79-lander-r4.md; derived-files pending context-map.json"}
```

## Reframe + Ambition

**Reframe:** the CI red was not lake-ingest freshness or cache logic reverting; it was a transport env variable from land-check (`TDTOBS_OWNER_TESTS_CAP`) leaking into the selected pytest process, changing verify-changed's argv for tests that did not isolate it. **Ambition:** make the two verify-changed test modules honest under any ambient land-check env without weakening the timeout-budget contract, cache miss reasons, opt-out, or skip-guard/observer semantics.

## 1. Root cause (exact)

- `scripts/land_check.py` runs `python scripts/verify_changed.py --base <sha>` with `env={**os.environ, "TDTOBS_OWNER_TESTS_CAP": "1200"}`.
- `scripts/verify_changed.py::_selected_timeout` reads that variable and appends `TIMEOUT=<budget>` to the selected child argv; the owner-tests child pytest also inherits `TDTOBS_OWNER_TESTS_CAP=1200`.
- Six tests in `scripts/tests/test_verify_changed_cache.py` assert the child argv exactly as `("make", "tests FILES=...")`; under the inherited cap they received `("make", "tests FILES=... TIMEOUT=1169")`.
- Eight failures in `scripts/tests/test_verify_changed_selection.py` came from `RealSelectedRun`: it parsed `argv[2:].removeprefix("FILES=").split()`, so `TIMEOUT=1169` became a pytest path and the real child exited 5 (no tests collected).
- `scripts/tests/test_verify_changed.py` already cleared `verify_changed.OWNER_TESTS_CAP_ENV` in its autouse fixture; the cache and selection modules did not. The red is deterministic, not flaky.
- CI log red list showed 10 ids because `scripts/land_rows.py::red_nodeids` caps at `RED_TAIL`; the same command locally fails 14 tests (6 cache + 8 selection function/param cases).

## 2. Fix

Added an autouse fixture to both affected test modules:

```python
@pytest.fixture(autouse=True)
def _owner_tests_cap_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    """land-check's cap is transport into the gate, never ambient input to these tests."""
    monkeypatch.delenv(verify_changed.OWNER_TESTS_CAP_ENV, raising=False)
```

Production code is unchanged. The timeout-budget contract stays pinned by `scripts/tests/test_verify_changed.py::test_the_owner_tests_cap_carries_a_timeout_budget_into_make_tests`; cache miss/error/opt-out reasons, freshness warnings, selection joins, skip guard and observer paths are untouched.

## 3. TDD red -> green

- Red reproduction (same input that CI ran): `TDTOBS_OWNER_TESTS_CAP=1200 uv run pytest scripts/tests/test_verify_changed_cache.py scripts/tests/test_verify_changed_selection.py -q` -> **exit 1**, 14 failed, 19 passed in 49.23s.
- Green after fix, same command: `TDTOBS_OWNER_TESTS_CAP=1200 uv run pytest scripts/tests/test_verify_changed_cache.py scripts/tests/test_verify_changed_selection.py -q` -> **exit 0**, 33 passed in 39.43s.
- Neighbor focused set under cap env (verify-changed, cache, selection, selection lake write, land_check workers, visibility run cache/catchup/lake): **exit 0**, 130 passed in 56.71s.
- Base focused run before fix without cap env: **exit 0**, 33 passed in 42.71s.

## 4. Performance

No perf change: test-only env isolation; no production code, cache, lake or selection changes.

## 5. Cleanup and limits

- Tests used `tmp_path` fixtures and cleaned their repo-relative `.cache/selc-probe-*` folders in `finally`; no leftover probes or temp files in the worktree.
- No old worktree, cache or deletion branch was touched; the held delete-cache lane was not duplicated. The lane worklog sidecar is the normal progress record.
- Limits: the fixture shields the unit tests; the production timeout transport remains intentionally active under land-check and is covered in `test_verify_changed.py`. No remote CI rerun is possible without push (none performed).
- Friction: land-check's private cap env leaked into selected tests, and only one of three verify_changed test modules cleared it -> cost one CI red cycle with 14 failures (10 listed) -> smallest fix is the autouse fixture in the two modules, or one shared clear in `scripts/tests/conftest.py`.

## 6. Exact changed files

- `scripts/tests/test_verify_changed_cache.py`
- `scripts/tests/test_verify_changed_selection.py`
- `evidence/worklogs/lanes/ci-verify-changed-cache-red-1.md`
- Derived `evidence/context-map.json` refreshed after tracked worklog.

## 7. Checks run

- Focused red -> green and neighbor pytest commands: see §3 and LOG.
- `make lane-finish LANE=ci-verify-changed-cache-red-1 BASE=ca620d3ca` at commit e676fae11: worklog valid, derived-pins **exit 0**, context-map-write **exit 0** (703 docs), verify-static-changed **exit 0** (INFO 0 errors), context-map-check **exit 0**, derived-files exit 1 because new `evidence/context-map.json` awaited its final commit.
- `make log-lint`: **exit 1**, pre-existing unrelated red `land-79-lander-r4.md` (missing lane start row); our worklog has 0 red.
- `make verify-static-changed BASE=ca620d3ca`: **exit 0** at the committed clean tip (includes scoped comments/sizes/context-map).

## 10. Tools I did not use, and why

- make verdict — not_run: no merge gate in this test-only fix lane.
- make cost — not_needed: no spend decision in an environment-isolation test fix.
- make lanes — not_used: single private worktree, no shared-checkout file edit.
- make explain — not_used: brief named exact files and gates to run.
