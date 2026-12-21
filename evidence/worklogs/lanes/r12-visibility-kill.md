# r12-visibility-kill — work log

**Tip at start:** 8d4259bc2 (lane/r12-visibility-kill)
**Files touched:** harness/tests/test_visibility_run_kill.py

## Finding

CI r11 owner-tests ran `harness/tests/test_visibility_run_kill.py::test_a_hard_killed_run_without_a_receipt_is_unreported_not_clean`
under `make tests` -> `scripts/tests_cmd.py`, which exports `MEMGUARD_RECEIPT=<outer guard receipt>`.
`_env()` copied `os.environ`, so the test's inner `memguard.sh` (called with `receipt=None`) inherited
that path and appended `MEMGUARD: KILLED FOR TIMEOUT ...` to the outer receipt; the inner observer
also inherited the same `MEMGUARD_RECEIPT` in its manifest and `killer.refine()` attributed the run
to `cap` instead of `unreported`. CI-only because a direct pytest invocation has no ambient
`MEMGUARD_RECEIPT`.

## Fix

`_env()` now strips inherited guard/observer env (`MEMGUARD_RECEIPT`, `MEMGUARD_RECEIPTS`,
`TDTOBS_*` from outer `make tests`/observer) before applying explicit test `extra`. Assertions unchanged.
Only this test file changed.

## Evidence

- Red before (ambient receipt):
  `MEMGUARD_RECEIPT=/tmp/outer-guard-r12.receipt uv run pytest -q -p no:randomly harness/tests/test_visibility_run_kill.py::test_a_hard_killed_run_without_a_receipt_is_unreported_not_clean`
  -> exit 1, 4.05s, `AssertionError: assert 'cap' == 'unreported'` at line 331 (4.40s wall).
- Green after (same env):
  same command -> exit 0, `1 passed in 3.93s` (4.33s wall), receipt file absent.
- Full file without ambient env:
  `uv run pytest -q -p no:randomly harness/tests/test_visibility_run_kill.py` -> exit 0,
  `6 passed in 14.71s`.
- Baseline before fix without ambient env: exit 0, `1 passed in 4.27s` (so the test was launcher-only).
- `uv run ruff format --check` and `uv run ruff check` on the file: pass.

## Cross-owner note

Other tests that invoke inner `observe run`/`memguard.sh` may inherit the same `make tests` env
(sibling `_env` helpers); not changed here (owned file only). No push/merge performed.
