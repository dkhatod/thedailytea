# STATE — lane/ci-land-suite-headroom-1

## Done
- Trial-merged `lane/land-suite-coverage-gap-1` @ `874a16656` onto floor `8b4a44baa`
  (merge commit `eb3c49056`); base for this lane's diff is `874a16656`.
- Red-first tests added: `scripts/tests/test_land_check_red.py` (failed_nodeids lake unit,
  lake-backed red observed suite, observer native junit fallback, green observed suite) and
  `harness/tests/test_verify_jobs.py` (land-suite timeout pin 35).
- Red proof: 2 failed in test_land_check_red (ingest line as summary, no observer junit fallback);
  timeout pin failed 25 != 35.

## Next command
Edit `scripts/land_check.py` (filter observer noise from `_summary`, observer junit fallback)
and `.github/workflows/verify.yml` (timeout 25 -> 35 + dated comment), then docs + worklog.

## Last thing that worked
`uv run pytest scripts/tests/test_land_check_red.py -q` reproduced the CI line
`land-suite: red — no green receipt written (pytest exit 1: observer: 2 receipt(s) folded into the lake)`.
