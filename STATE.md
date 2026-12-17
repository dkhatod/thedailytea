# Lane perf-loop-b-bench — state

Branch `lane/perf-loop-b-bench` off `origin/land/final5` = `c7178e1f5`; worktree `/tmp/wt-plb`;
base sha for checks: `c7178e1f5`. Worklog: `evidence/worklogs/lanes/perf-loop-b-bench.md`.

**Done.** `scripts/probes/compose_bench.py` (+ `compose_bench_summary.py` pure, `compose_bench_pool.py`
freeze), `make bench`, `harness/perf/bench.json` (baseline: n=5, p50 46.26 s, pool_sha
66afbcea53bc, edition_items 80 rows sha b04f7af98ee4, page_plan 1954568 B), `explain` row (split to
`explain_non_gates_probes.py`), selftest `[[registered]]`, census row + `census_classes.py` split,
docs in `docs/composition-engine-operating.md`, projection doc counts, report page and stamps.

**Open question / next.** `make tip-audit ARGS=--require-tip` is 65/66: the `suite` check wants
`make land-suite` at this tree (~749 s whole suite, skipped per the lane rule). `verify-changed`
falls back to the whole suite because `evidence/projection/census.py` has no static importer; ran
the 157 owning tests directly (green). `make verify-changed`, `check_sizes --changed c7178e1f5`
(0 over budget, 1 named-debt ceiling), `static_delta --base c7178e1f5` (PASS), `rederive` (all pins
green, 0 stale walls) were run.

**Last thing that worked.** Owning tests: 157 passed; `scripts/tests/test_compose_bench.py` 16
passed; two independent bench runs gave identical `edition_items` hash and normalised frame digest.
