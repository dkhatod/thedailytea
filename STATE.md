# STATE — lane/ci-land-suite-headroom-1

## Done
- Trial-merge `lane/land-suite-coverage-gap-1` @ `874a16656` (merge `eb3c49056`); diff base 874a16656.
- `scripts/land_check.py`: red summary filters observer ingest lines; prints lake nodeids via
  `land_rows.failed_nodeids`, then observer `native/pytest.xml` fallback.
- Moved `red_nodeids`/`junit_failed` to `scripts/land_rows.py` (land_check 679/700 budget,
  sizes 0 over).
- `.github/workflows/verify.yml`: land-suite timeout 25 -> 35 + dated comment.
- Docs: LANDING.md, decisions.md dated raise + floor caveat.
- Tests: `test_land_check_red.py` (lake, observer junit, green), `test_land_suite_timeout.py`
  (timeout pin moved out of 151-line `test_verify_jobs.py`).
- Checks so far: 51 passed owning tests; static_delta PASS vs 874a16656; sizes 0 over; seam exit 0.

## Next command
Write worklog final, commit, run rederive.py on clean tree, commit derived, run verify-changed
BASE=8b4a44baa, update worklog/STATE, rederive if stamps move, tip-audit.

## Last thing that worked
`uv run pytest scripts/tests/test_land_check*.py scripts/tests/test_land_suite_*.py harness/tests/test_verify_jobs.py harness/tests/test_land_suite_timeout.py -q` -> 51 passed.
