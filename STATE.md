# STATE — lane/capacity-rung-dynamic-1

## Done
- One policy loader: admission (`capacity_guard.main`) reads `load_profile(environ=...).policy`;
  `load_profile` reads the TOML once via `capacity.read_tables`; `reserve`/`capacity-report` use the
  same seam. Profile keys (`cpu_budget`, `nice`, ...) now reach admission.
- Personal env rungs: `capacity.ENV_RUNG_KEYS` maps 8 scalar POLICY_KEYS to `MEMGUARD_<RUNG>`;
  precedence explicit `--policy`/`MEMGUARD_CAPACITY_POLICY` > env rungs > profile > file > defaults;
  malformed/unknown rung-like env refused naming var + accepted rungs; `Policy.origins` prints
  `cpu_budget 5 (MEMGUARD_CPU_BUDGET)` from `Policy.note()`.
- `harness.toml [capacity] cpu_budget = 5` (dated owner rung 18 Dec); CAPACITY.md rung table + env
  table/one-sentence rule; testing-visibility.md mentions updated.
- Owning tests green: `test_capacity*.py` 55 passed; `scripts/tests/test_memguard.py`,
  `test_receipt_lane.py`, `test_receipt_width.py` 18 passed.

## Next command
- Run brief checks (verify-changed BASE=8b4a44baa, sizes, static_delta, seam, worklog, walls
  refresh detached + rederive at final commit, tip-audit, log-lint).

## Last thing that worked
`uv run pytest harness/tests/test_capacity.py harness/tests/test_capacity_profile.py -q` -> 55 passed.
