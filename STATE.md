# STATE — lane eval-loop-followups-1 (open-edition-eval-1 review followups 1–6 closed)

Worktree `/tmp/wt-elf1`, branch `lane/eval-loop-followups-1`, base `origin/land/final5` @ `dc03238a2`.
No merge/push; land-suite/verify-fast/verify-full never run. Worklog:
`evidence/worklogs/lanes/eval-loop-followups-1.md` (LOG + §10 clean).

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

## Final checks (at this tree)
- tests: 42 passed (eval, open-edition, readers, check_perf, bytes, census classes).
- `make eval ARGS="--bench-json harness/perf/bench.json --perf-dir /tmp/oee1-eval-perf-clean"`
  reproduces baseline/ladder rows; `make check-perf` green (5 journeys, 1 byte pin, 8 shares).
- `make verify-static-changed BASE=dc03238a2`: green (5 python files, 20 tests).
- `make check-sizes`: 2217 files, 1671 budgets, 0 over budget, 31 over-ceiling named debt.
- `static_delta --base dc03238a2`: PASS 0 introduced; seam: no seam touches.
- `rederive.py` at final commit: every pin matches; census 100 in universe, tip-audit total 142 /
  records 92, EXPECTED 190 scripts, reachable 338/9/1/0, walls-refresh 0 of 4 stale.
- `tip-audit --require-tip`: 81/82, 1 red = the lander's suite receipt (`evidence/suite_green.json`
  stale at 774fc9eb), 0 of 4 walls stale, tree clean.
- `worklog_lint.py`: own log clean; 27 pre-existing red logs unchanged.

## Next command
- Review/land by the owner; no lane work left.
