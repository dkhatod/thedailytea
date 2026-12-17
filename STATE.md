# STATE — lane/perf-loop-b-bench-followups

Branch `lane/perf-loop-b-bench-followups`, worktree `/tmp/wt-plbf`.
Base: `lane/perf-loop-b-bench-pass3` = `24ddfbb1d` (NOT in `origin/land/final5` — checked with
`git merge-base --is-ancestor`, exit 1). Stack: `lane/perf-loop-a-stages-pass2` merged at
`8599b992f` (its eight `compose.<family>` stages; conflicts were derived-only).

## Done
- `8599b992f` merge of A's stages into the bench lane (conflicts derived-only: `STATE.md`,
  `docs/projection-layer-design.md`, `evidence/projection/census.json`, `harness/report/report.{html,md}`,
  `scripts/reachable_pins.json`, `scripts/tip_stamps.json` — taken from the bench side).
- `0c5546c05` the record is `tdt.bench.v2`: `profile`, resolved `workers`, `cores`,
  `families.<stage>.share_pct` (100 × family median / compose median, the report's arithmetic),
  no `wall_s`; `validate_record` refuses a record missing `profile`/`workers`; the freeze SELECT
  reads `users` identity columns only and emits a placeholder name/digest.
- `c0add774f` `TELEMETRY_DIR_ENV = "TDT_TELEMETRY_DIR"`: merging A's strict `TDT_` namespace guard
  made `scripts/migrate.py` refuse the bench's stale env spelling (every run exited 2 NOT
  MEASURED before an issue); a test scans the probe for `TDT_` literals against
  `Settings.tdt_env_names()`. Operating doc's bench section rewritten to the v2 shape.

## Last thing that worked
`uv run pytest scripts/tests/test_compose_bench.py -q` — 22 passed in 0.22 s (7 mutations bit).

## Next command
Finish the two post-fix repeat runs (`make bench ARGS="--record --label baseline"` and
`make bench ARGS="--label repeat-2"` at the same clean commit), fill the worklog numbers, update
`harness/perf/bench.json` from the first run, re-derive pins (`scripts/rederive.py`), run
`make verify-changed BASE=24ddfbb1d`, `check_sizes --changed`, `static_delta`, seam gate,
`make tip-audit ARGS=--require-tip`.

## Open question
Whether the committed `harness/perf/bench.json` should carry the fresh run's numbers (it does —
pool re-frozen with the narrowed `users` SELECT changes `pool_sha`) or keep the 46258 ms baseline
from a pool that no longer exists. A `pool_sha` no pool can reproduce is a pin nobody can compare.
