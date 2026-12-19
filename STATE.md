# STATE — lane/slow-test-timeout-policy-1-pass2

## Done
- a9263d593: red-first session-line tests in `backend/tests/test_hang_guard.py` pin effective deadlines
  under `--timeout=1`, `-o timeout=1`, default ini 300, `PYTEST_TIMEOUT=7`, and `--timeout=0`; red 3
  failed, 2 passed in 4.36 s.
- 6e9f1a535: root `conftest.py` `_effective_body_timeout` resolves `--timeout` -> `PYTEST_TIMEOUT` ->
  ini `timeout` for the session line; slow items stay 900 s; `pytest_sessionfinish` docstring updated;
  green 5 passed in 4.03 s. Mutation back to ini-only reading fails 3 tests (4.85 s), restored.
- docs/harness/LANDING.md outer-bound sentence names the 600 s `make tests` memguard and land-79's
  `verify_changed` `TIMEOUT=<cap - static - 30>` (~1170 s) propagation ordering (until it lands 600 s is
  the effective bound; 900 s slow deadline is not the effective bound under make tests).
- evidence/worklogs/lanes/slow-test-timeout-policy-1.md provenance corrected: `make walls-refresh` rows
  for parameter-proofs 127.8 s / scenarios 15.2 s / sabotage red 351.4 s at cd5052122, second pre-fix red
  261.1 s at 0f14596aa, green sabotage 289.1 s at 7b19fff4b, final scenarios 10.3 s at cb02dd627;
  non-existent target removed; narrative says two pre-fix red re-reads.

## Proof
- Owning tests: `make tests FILES="backend/tests/test_hang_guard.py backend/tests/test_per_test_timeout.py harness/tests/test_visibility_progress.py"`
  -> 27 passed in 30.95 s (33 s, peak 246 MB, exit 0).
- Static: verify-static-changed BASE=72b3d20ee green for 2 changed python files; static_delta PASS new 0
  pre-existing 0; sizes 0 over; seam 0; comments 0 unmarked; context-map green after write.
- Followup 1 note: land-79 first (verify_changed TIMEOUT propagation, ~1170 s) resolves 900 vs 600
  effective bound; conflicts 9 files with land-79 recorded for lander; no merge/push.

## Next command
- Commit this STATE/worklog, rerun rederive (expect 0 stale) and context_map --check LAST, log-lint,
  tip_audit --require-tip (expect 96/97, only lander suite_green stale, 0/4 walls STALE), then report final
  sha and hand to review(`slow-test-timeout-policy-1-pass2`).

## Open question
- 600 s `make tests` memguard bounds the selected child at this base; land-79's TIMEOUT propagation must
  land first for the 900 s slow deadline to be the effective bound under verify-changed/owning-tests.
- land-79 conflicts to record: docs/testing-and-deployment.md, docs/decisions.md, docs/harness/LANDING.md,
  STATE.md, verify_changed.py/land_check.py/land_rows.py (not touched here); 9 files total for the lander.
