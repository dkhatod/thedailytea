# STATE — lane/ci-land-suite-headroom-1

## Done
- Trial-merge of `lane/land-suite-coverage-gap-1` @ `874a16656` (merge `eb3c49056`); diff base 874a16656.
- `scripts/land_check.py`: `_summary` filters observer ingest/warning lines; red suite prints
  lake nodeids via `failed_nodeids`, then observer `native/pytest.xml` fallback.
- `.github/workflows/verify.yml`: land-suite `timeout-minutes` 25 -> 35 with dated comment.
- `docs/harness/LANDING.md`, `docs/decisions.md`: dated raise + floor caveat.
- Tests: `scripts/tests/test_land_check_red.py` (lake nodeids, observer junit, green),
  `harness/tests/test_verify_jobs.py` (timeout pin). All 46 landing tests green.

## Next command
Run checks (verify-changed BASE=874a16656, sizes, static delta, seam), write worklog LOG/§10,
rederive at FINAL commit, tip-audit.

## Last thing that worked
`uv run pytest scripts/tests/test_land_check*.py scripts/tests/test_land_suite_*.py -q` -> 46 passed.
