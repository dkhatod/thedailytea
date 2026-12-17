# Lane perf-loop-b-bench-pass2 — state

Branch `lane/perf-loop-b-bench-pass2` off `lane/perf-loop-b-bench` = `b0ad601a9`
(not in `origin/land/final5` 8abaa7ce6); worktree `/tmp/wt-plb2`. Base sha for checks:
`b0ad601a9`. Worklog: `evidence/worklogs/lanes/perf-loop-b-bench-pass2.md`.

**Done.** PROVENANCE row for `bench` in `scripts/explain_provenance.py` (record
`harness/perf/bench.json, harness-local/performance/bench/<label>.json`, readers 0, invoker
manual, declared: `[[registered]]` not `[[instrument]]`, no second code reader yet).
`test_explain_provenance.py` + `test_explain_targets.py` + `test_explain.py`: 51 passed;
`make explain ARGS=bench` works.

**Next.** Write the pass2 worklog, commit (so `git grep` sees it), run
`uv run python scripts/rederive.py` at that tree, commit `evidence/projection/census.json`
(+ any other derived file it names), verify
`test_projection_census.py::test_the_committed_census_is_what_the_script_prints_now`, then
`make verify-changed BASE=b0ad601a9`, `check_sizes --changed`, `static_delta`,
`make tip-audit ARGS=--require-tip`.

**Last thing that worked.** The provenance blocker went green: 51 passed in 1.56 s.
