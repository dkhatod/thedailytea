# STATE — lane/capacity-rung-dynamic-1

## Final sha
- 23755a94e style(capacity): mark or delete added comments so the comments gate stays green
- Parent chain: 3a0c69096 pins -> fc47ac0f1 wall receipt (rederive clean at 3a0c) -> 23755a94e.

## Done
- One policy loader: `capacity_guard.main` uses `load_profile(environ=...).policy`; admission and
  `conftest.py` share it; `load_profile` reads the policy TOML once (`read_tables`).
- `MEMGUARD_<RUNG>` env rungs over 8 scalar POLICY_KEYS, precedence explicit `--policy` /
  `MEMGUARD_CAPACITY_POLICY` > env rungs > active `[profile.*]` > `harness.toml [capacity]` > defaults;
  malformed/unknown rung-like env refused naming var + accepted rungs; `Policy.origins` prints
  `cpu_budget 5 (MEMGUARD_CPU_BUDGET)`; `harness.toml [capacity] cpu_budget = 5` (owner rung 18 Dec).
- CAPACITY.md rung table + env table/one-sentence precedence; testing-visibility mentions.
- Policy/loaders live in `capacity_profile.py` (re-exported from `capacity.py`) to fit 700-line ceilings.
- Worklog `evidence/worklogs/lanes/capacity-rung-dynamic-1.md` (log-lint 0 red); rederive clean at
  23755a94e (0 of 4 walls stale, report unchanged); context-map current.

## Checks at final tree
- `make verify-changed BASE=8b4a44baa`: green, 406 passed, 1 skipped, static 17.9 s + tests 412.8 s =
  435.1 s, 27 of 879 test files selected (run on the identical pre-commit content; commit adds only
  the comment-gate fixes already included in that run).
- `pytest harness/tests/test_capacity.py harness/tests/test_capacity_profile.py -q`: 55 passed;
  with `scripts/tests/test_memguard.py` + `test_receipt_lane.py` 72 passed.
- `check_sizes --changed --base 8b4a44baa`: 4 changed, 0 over budget, 0 over ceiling.
- `static_delta --base 8b4a44baa`: PASS (0 introduced, 11 pre-existing); seam exit 0; comments 0 added.
- walls refresh detached at 2236cb909 (all four green), rederive at 3a0c69096 re-signed sabotage +
  parameter-proofs green after census pin commit; rederive at 23755a94e clean, 0 stale.
- `make tip-audit ARGS=--require-tip`: 91/92 (the one red is `evidence/suite_green.json` stale — the
  lander's `make land-suite` receipt, as briefed).

## Next command (lander)
- `make land-suite` / land the branch; suite receipt is the lander's.

## Last thing that worked
`uv run python scripts/rederive.py` -> every pin matches this tree; 0 of 4 walls to re-read.
