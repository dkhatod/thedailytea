# r12-visibility-kill — work log

**Tip at start:** 8d4259bc2 (lane/r12-visibility-kill)
**Files touched:** harness/tests/test_visibility_run_kill.py; harness/tests/visibility_env.py (integrator split)

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "MEMGUARD_RECEIPT=/tmp/outer-guard-r12.receipt uv run pytest -q -p no:randomly harness/tests/test_visibility_run_kill.py::test_a_hard_killed_run_without_a_receipt_is_unreported_not_clean", "exit": 1, "why": "red before: assert 'cap' == 'unreported' at line 331"}
{"t": null, "stamp": "none", "cmd": "MEMGUARD_RECEIPT=/tmp/outer-guard-r12.receipt uv run pytest -q -p no:randomly harness/tests/test_visibility_run_kill.py::test_a_hard_killed_run_without_a_receipt_is_unreported_not_clean", "exit": 0, "why": "green after: 1 passed in 3.93s, receipt absent"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly harness/tests/test_visibility_run_kill.py", "exit": 0, "why": "full file: 6 passed in 14.71s"}
{"t": null, "stamp": "none", "cmd": "uv run ruff format --check && uv run ruff check harness/tests/test_visibility_run_kill.py", "exit": 0, "why": "format and lint clean"}
{"t": null, "stamp": "none", "cmd": "integrator: split _env to harness/tests/visibility_env.py and re-ran nodeid/full file at a73223bff", "exit": 0, "why": "size 394/399; nodeid green 3.51s, full file 6 passed 13.70s"}
```

## Finding

CI r11 owner-tests ran `harness/tests/test_visibility_run_kill.py::test_a_hard_killed_run_without_a_receipt_is_unreported_not_clean`
under `make tests` -> `scripts/tests_cmd.py`, which exports `MEMGUARD_RECEIPT=<outer guard receipt>`.
`_env()` copied `os.environ`, so the test's inner `memguard.sh` (called with `receipt=None`) inherited
that path and appended `MEMGUARD: KILLED FOR TIMEOUT ...` to the outer receipt; the inner observer
also inherited the same `MEMGUARD_RECEIPT` in its manifest and `killer.refine()` attributed the run
to `cap` instead of `unreported`. CI-only because a direct pytest invocation has no ambient
`MEMGUARD_RECEIPT`.

## Fix

`_env()` strips the inherited guard/observer keys `MEMGUARD_RECEIPT`, `MEMGUARD_RECEIPTS`,
`TDTOBS_RUN_ID_OUT`, `TDTOBS_TESTS_OBSERVE`, `TDTOBS_PYTEST_COUNTS`, `TDTOBS_RUN_DIR`,
`TDTOBS_RUN_ID`, `TDTOBS_BINDING_ID`, `TDTOBS_STAGE`, `TDTOBS_ATTEMPT` before applying explicit
test `extra`. `MEMGUARD_QUIET` is not in the tuple: every guard-launching test sets it explicitly.
Assertions unchanged. In the integrated tree the helper lives in `harness/tests/visibility_env.py`
and `test_visibility_run_kill.py` imports it as `_env`, keeping the test at 394/399 lines.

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

## 10. Tools I did not use, and why

- make verdict — not_run: test-only env isolation fix lane, no merge gate.
- make cost — not_needed: no spend decision.
- make lanes — not_used: private worktree, single owned file.
- make explain — not_used: brief and worklog evidence named the exact file and nodeid.
