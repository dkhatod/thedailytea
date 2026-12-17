# Lane perf-loop-b-bench — state

Branch `lane/perf-loop-b-bench` off `origin/land/final5` = `c7178e1f5`; worktree `/tmp/wt-plb`;
base sha for checks: `c7178e1f5`.

**Next command:** write `scripts/probes/compose_bench.py` (pure summariser + thin DB runner),
`make bench`, then `uv run pytest scripts/tests/test_compose_bench.py -q` to green.

**Open question:** family rows are `not measured` on this tree (lane A's 8 `compose.<family>`
stages are not landed); the bench records that and never invents a share.

**Last thing that worked:** `scripts/tests/test_compose_bench.py` is written and red (module
missing) — the summariser, refusals, record shape, hash, normalised page_plan, re-date and
`make bench` argv are pinned.
