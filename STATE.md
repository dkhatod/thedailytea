# Lane perf-loop-b-bench — state

Branch `lane/perf-loop-b-bench` off `origin/land/final5` = `c7178e1f5`; worktree `/tmp/wt-plb`;
base sha for checks: `c7178e1f5`.

**Next command:** final `make bench ARGS="--record --label baseline"` (~5 min, perl alarm 600)
to write `harness/perf/bench.json` at this commit, then `make rederive` on the clean tree,
`make verify-changed BASE=c7178e1f5`, `check_sizes --changed c7178e1f5`,
`static_delta --base c7178e1f5`, `make tip-audit ARGS=--require-tip`, worklog, report.

**Open question:** family rows are `not measured` on this tree (lane A's 8 `compose.<family>`
stages are not landed); the bench records that and never invents a share. Followup for C: pin
keys mirror `harness/perf/bench.json` (`compose_p50_ms`, `families.<stage>.share` or
`measured: false`, `pool_sha`, `n`, `edition_items.sha256`, `page_plan.sha256`).

**Last thing that worked:** `scripts/tests/test_compose_bench.py` 16 passed; probe split into
`compose_bench.py` (CLI+runner, 691 lines), `compose_bench_summary.py` (pure), 
`compose_bench_pool.py` (freeze); pinned clock to `snapshot_at` gave identical
`edition_items` hash and identical normalised `page_plan` digest across two runs.
