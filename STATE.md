# STATE — lane/slow-test-timeout-policy-1-pass2

## Done
- a9263d593: red-first session-line tests in `backend/tests/test_hang_guard.py` pin effective deadlines
  under `--timeout=1`, `-o timeout=1`, default ini 300, `PYTEST_TIMEOUT=7`, and `--timeout=0`; red 3
  failed, 2 passed in 4.36 s.
- 6e9f1a535: root `conftest.py` `_effective_body_timeout` resolves `--timeout` -> `PYTEST_TIMEOUT` ->
  ini `timeout` for the session line; slow items stay 900 s; `pytest_sessionfinish` docstring updated;
  green 5 passed in 4.03 s. Mutation back to ini-only reading fails 3 tests (4.85 s), restored.
- 337826919: docs/harness/LANDING.md outer-bound sentence names the 600 s `make tests` memguard and
  land-79's `verify_changed` `TIMEOUT=<cap - static - 30>` (~1170 s) propagation ordering; pass1 worklog
  provenance corrected (make walls-refresh rows, real target, two pre-fix red re-reads, 289.1 s cert).
- dfb40742b, d27d0a373: pass2 worklog, context-map and wall stamps; scenarios re-read at dfb40742b
  green 11.7 s (scenarios 49 cases), parameter-proofs 51.6 s at 337826919, 0 of 4 walls STALE.

## Proof
- Owning tests: `make tests FILES="backend/tests/test_hang_guard.py backend/tests/test_per_test_timeout.py harness/tests/test_visibility_progress.py"`
  -> 27 passed in 30.95 s (33 s, peak 246 MB, exit 0).
- Static: verify-static-changed BASE=72b3d20ee green for 2 changed python files; static_delta PASS new 0
  pre-existing 0; sizes 0 over; seam 0; comments 0 unmarked; rederive every pin matches; context-map green.
- log-lint: 0 red, 235 tracked logs; tip_audit --require-tip: 96/97 checks, only lander-owned
  suite_green receipt stale, 0 of 4 walls STALE at d27d0a373.
- Followup 1 note: land-79 first (verify_changed TIMEOUT propagation, ~1170 s) resolves 900 vs 600
  effective bound; conflicts 9 files with land-79 recorded for lander; no merge/push.

## Next command
- Commit this STATE/context-map, rerun context_map --check LAST, report final sha and hand to
  review(`slow-test-timeout-policy-1-pass2`).

## Open question
- 600 s `make tests` memguard bounds the selected child at this base; land-79's TIMEOUT propagation must
  land first for the 900 s slow deadline to be the effective bound under verify-changed/owning-tests.
- land-79 conflicts to record: docs/testing-and-deployment.md, docs/decisions.md, docs/harness/LANDING.md,
  STATE.md, verify_changed.py/land_check.py/land_rows.py (not touched here); 9 files total for the lander.
