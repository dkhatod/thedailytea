# STATE — lane/ci-land-suite-headroom-1

## Done
- Trial-merge `874a16656` (merge `eb3c49056`) onto floor `8b4a44baa`; diff base for this lane = `874a16656`.
- `scripts/land_check.py`: `_summary` filters observer ingest/warning lines; red path prints lake nodeids via `land_rows.failed_nodeids`, then observer `native/pytest.xml` fallback. `red_nodeids`/`junit_failed` moved to `scripts/land_rows.py` (land_check 679/700).
- `.github/workflows/verify.yml`: land-suite `timeout-minutes: 35` (owner-approved 25 -> 35 on 18 Dec, rot #15) with dated comment; Postgres/npm/rg steps kept.
- Docs: LANDING.md + decisions.md dated raise and floor caveat (18 fast + 18 slow reds, owner fresh-clone-reds).
- Tests: `scripts/tests/test_land_check_red.py` (failed_nodeids lake unit, lake-backed red suite names nodeids and no ingest line, observer junit fallback, green suite), `harness/tests/test_land_suite_timeout.py` (timeout pin).
- Checks: owning tests 51 passed; verify-changed BASE=874a16656 green (358 passed, 0 failed, 1 skipped, static 37.8 s + tests 406.5 s = 450.0 s at 4 workers; floor BASE=8b4a44baa timed out at 600 s on 58-file selection — floor cost noted); sizes 0 over; static_delta PASS; seam exit 0; log-lint 0 red; rederive + walls signed at this tree.

## Next command (for the reviewer / lander)
Review `ci-land-suite-headroom-1`; the lander earns the whole-suite receipt (`make land-suite`) and rederives after landing. No merge/push by this lane.

## Last thing that worked
`uv run python scripts/rederive.py` clean-tree pass: derived pins green, report unchanged, walls signed (sabotage 66/69 baseline red, parameter-proofs 17/17, scenarios 49).
