# STATE — lane eval-loop-followups-1 (close open-edition-eval-1 review followups 1–6)

Worktree `/tmp/wt-elf1`, branch `lane/eval-loop-followups-1`, base `origin/land/final5` @ `dc03238a2`.
No merge/push; land-suite/verify-fast/verify-full never run.

## Done in this commit
- followup 3: `eval_render.print_leaderboard` ranks per unit and prints share only with a parent.
- followup 4: `journeys.toml` open-edition targeted rows carry `fixture`; row/ladder print it.
- followup 6: `evidence/projection/census_classes.py` docstring names the current three-map split.
- followup 2/5 docs in `docs/harness/PERF.md` (9 warm / 10 cold routes; clean telemetry dir sentence).
- Red-first tests added in `scripts/tests/test_eval.py` and `scripts/tests/test_eval_open_edition.py`.

## Next command
- Re-record `harness/perf/eval.json` against clean telemetry dir `/tmp/oee1-eval-perf-clean`:
  `make eval ARGS="--bench-json harness/perf/bench.json --perf-dir /tmp/oee1-eval-perf-clean --record"`
  then `make check-perf`, `make eval` (scorecard/ladder), tests, static/sizes/seam/rederive/tip-audit/log-lint.

## Open question
- `evidence/worklogs/lanes/eval-loop-followups-1.md` + final rederive/report pending; census/records counts may move.
