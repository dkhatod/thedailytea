# STATE — lane eval-loop-followups-1 (open-edition-eval-1 review followups 1–6 closed)

Worktree `/tmp/wt-elf1`, branch `lane/eval-loop-followups-1`, base `origin/land/final5` @ `dc03238a2`.
No merge/push; land-suite/verify-fast/verify-full never run. Worklog:
`evidence/worklogs/lanes/eval-loop-followups-1.md`.

## Closed followups
1. **eval.json re-recorded** at `9eec1ee0d` after the open_edition pin: `open_edition` baseline_ms
   120.0 / `plan_bytes` baseline_bytes 13,301.0, xbase 1.00 / x10x 10.00, status baseline; ladder
   prints both rows with targets ≤ 1,000 ms / ≤ 45,000 B; `make check-perf` green.
2. **PERF.md** route count fixed to 9 warm / 10 cold (one request per route; cold adds plan).
3. **Leaderboard** ranks per unit (ms then bytes, ranks restart) and prints `% of parent` only
   when `parent` exists; red-first test in `scripts/tests/test_eval.py`.
4. **Fixture note** in data: `fixture` on `journeys.toml` open-edition targeted rows, carried in
   `eval_sources.measure`, printed on scorecard rows and ladder lines; target 45,000 B named as
   the 60-item frame.
5. **Span rows clean run:** recorded against `/tmp/oee1-eval-perf-clean` (20 measured opens:
   detail n=20 13.1 ms, web n=20 29.0 ms, plan_api n=10 22.5 ms; warm-up and earlier failed runs
   excluded); PERF.md states `make eval` pools every segment in `--perf-dir`.
6. **census_classes.py docstring** rewritten to the current views/different/perf split.

## Last checks
- tests: 42 passed (eval, open-edition, readers, check_perf, bytes, census classes).
- `make eval ARGS="--bench-json harness/perf/bench.json --perf-dir /tmp/oee1-eval-perf-clean"`
  reproduces the baseline/ladder row output; `make check-perf` green.
- `make verify-static-changed BASE=dc03238a2`: green (5 python files, 20 tests).
- `make check-sizes`: 0 over budget, 31 over ceiling named debt.
- `static_delta --base dc03238a2`: PASS 0 introduced; seam: no seam touches.
- `rederive.py`: every pin matches; concepts consumer count 17→18; report/stamps need a clean
  commit.

## Next command
- Commit this tree, run `uv run python scripts/rederive.py` again for report + stamps, commit
  derived, then `make tip-audit ARGS=--require-tip` and `make log-lint`.
