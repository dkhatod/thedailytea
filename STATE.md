# Lane perf-loop-b-bench-pass2 — state

Branch `lane/perf-loop-b-bench-pass2` off `lane/perf-loop-b-bench` = `b0ad601a9`
(not in `origin/land/final5` 8abaa7ce6). Worktree `/tmp/wt-plb2`. Base for checks:
`b0ad601a9`. Worklog: `evidence/worklogs/lanes/perf-loop-b-bench-pass2.md`.

**Done.**
- Blocker 1 (`missing-provenance`): `Provenance("bench", "harness/perf/bench.json", 0, "manual"),
  # [[registered]], no code reader` in `scripts/explain_provenance.py` (file now 700/700 lines,
  budget 700). `make explain ARGS=bench` works; provenance/explain tests 51 passed.
- Blocker 2 (`census-stale-after-merge`): `rederive.py` re-ran; `evidence/projection/census.json`
  updated (tip-audit consumers 62→63, records 23→24; explain 84→85, docs 11→12; explain map
  18 334→18 341); `docs/projection-layer-design.md` numbers updated; `scripts/view.py`
  `full_budget_bytes` 18327→18341 fixed to 18341. `test_projection_census.py` 10 passed,
  `test_view.py` 34 passed / 1 skipped.

**Next.** Commit this worklog + STATE (so `git grep` sees the worklog), run `rederive.py` again
at the final tree, check whether the worklog moved the census consumer counts (it names
`explain_targets`, `tip-audit`), update the doc + view budget if so, commit the derived files
last, then `make verify-changed BASE=b0ad601a9`, `check-sizes --changed`, `static_delta`,
`make walls-refresh` (4 wall stamps stale on `scripts/explain_provenance.py`), and
`make tip-audit ARGS=--require-tip` (suite red is the lander's).

**Last thing that worked.** `static_delta --base b0ad601a9` PASS; `check_sizes --changed
b0ad601a9` 0 over budget (700/700); 212/212 selected tests green after the `view.py` fix (rerun
pending for the record).
