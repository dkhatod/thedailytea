# STATE — lane/capacity-rung-dynamic-1

## Done
- c037578d3 feat: admission (`capacity_guard.main`) reads `load_profile(environ=...).policy`; env rungs
  `MEMGUARD_<RUNG>` over 8 scalar POLICY_KEYS; precedence explicit `--policy`/`MEMGUARD_CAPACITY_POLICY`
  > env rungs > profile > harness.toml [capacity] > defaults; malformed/unknown refused naming var +
  accepted rungs; `Policy.origins` prints `cpu_budget 5 (MEMGUARD_CPU_BUDGET)`; harness.toml cpu_budget
  = 5 (dated owner rung 18 Dec); CAPACITY.md rung table + env table; testing-visibility mentions.
- a32180891 refactor: Policy/POLICY_KEYS/loaders moved to `capacity_profile.py` (re-exported from
  `capacity.py`) to fit 700-line ceilings; `load_profile` reads the policy file once; root conftest
  loaded by path in tests (avoids `scripts/tests/conftest.py` shadowing).
- Worklog `evidence/worklogs/lanes/capacity-rung-dynamic-1.md`; log-lint green (0 red).
- Checks: pytest capacity/profile/memguard/receipt 72 passed; sizes 4 changed 0 over; static_delta PASS
  (0 introduced, 11 pre-existing); seam exit 0; red-first profile gap test failed at floor (exit 0)
  then passed (exit 75, `refused after 1 s`, `holder=1`). Load: 1.702 ms/load plain, 1.986 ms with
  `MEMGUARD_CPU_BUDGET=5` (200 loads in one `uv run python -c`).

## Wall fixes after first refresh
- parity: moved whole() pyrefly ignore out (cast Any) and deleted its stale table row; removed new
  test no-matching-overload ignore; replaced new raw subprocess spawns with too many count by
  house `proc.run` + fcntl slot lock, so spawn-pins and suppression counts are unchanged.
- parity 77 passed; parameter-proofs 17 proved 0 red; capacity tests 55 passed.

## Context map
- evidence/context-map.json refreshed after docs edits (`context_map.py --write`); committed before
  final walls refresh so sabotage baseline is green.

## Next command
- `make walls-refresh ARGS=--detach` after this commit; commit only `scripts/tip_stamps.json`;
  `uv run python scripts/rederive.py`; `make tip-audit ARGS=--require-tip`; `make verify-changed
  BASE=8b4a44baa` (receipt = lander's).

## Last thing that worked
`uv run python harness/devx/worklog_lint.py` -> 0 red; `uv run pytest ...` 72 passed.
