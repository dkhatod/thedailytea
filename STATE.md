# STATE — lane eval-loop-followups-2

**Status: complete (residuals 1 and 2); residual 3 blocked on unlanded lane/eval-loop-followups-1.**
Branch `lane/eval-loop-followups-2`, worktree /tmp/wt-elf2, base origin/land/final5 @ 9c079cb3b.
No merge/push; land-suite/verify-fast/verify-full never run. Worklog:
`evidence/worklogs/lanes/eval-loop-followups-2.md` (## LOG + §10 clean).

## Premise correction (measured at base 9c079cb3b)
- Residual 3's leaderboard test (in `scripts/tests/test_eval.py`, named in
  reviews/eval-loop-followups-1.json) is **not on origin/land/final5**: lane/eval-loop-followups-1
  (6b8577f6a) is not an ancestor of 9c079cb3b (merge-base dc03238a2; only local lane/land-75
  contains it). The renderer change it pins (`eval_render.print_leaderboard` ranked per unit;
  share only with a parent) is absent here too, so porting the test alone would red. It was not
  duplicated; it applies after followups-1 lands.

## Done
- **Residual 1:** re-recorded `harness/perf/eval.json` with the explicit shared records path and
  the reviewed clean telemetry dir:
  `make eval ARGS="--bench-json harness/perf/bench.json --perf-dir /tmp/oee1-eval-perf-clean --journey-json harness-local/agent-workflow/records/studies/data/open-edition-eval-1/samples.json --record"`.
  Rows now carry the pin baselines (`open_edition` 120 ms, plan_bytes 13,301 B, xbase 1.00/x10x
  10.00) and clean span n (detail 13.1 ms n=20, web 29.0 ms n=20, plan_api 22.5 ms n=10), matching
  the reviewed followups-1 snapshot apart from command/commit/fixture. PERF.md states the shared
  records requirement for re-recording (fresh checkout records those rows NOT MEASURED n=0).
- **Residual 2:** `evidence/projection/census_classes_different.py` docstring now names
  `census_classes_perf.PERF_CLASSES` as a separately merged map; file stays 88/88 lines.

## Final checks
- Owning tests (test_eval*, test_check_perf*, test_census_classes): 39 passed in 0.39 s.
- `make check-perf`: green — 5 journeys, 1 byte pin, 8 family shares within pin.
- `make verify-static-changed BASE=9c079cb3b`: green — 1 changed python file, 88/88 budget;
  doc sweeps green after removing a citation of the absent followups-1 test from STATE.md.
- `make verify-changed BASE=9c079cb3b`: green — selected 5 of 893 test files (test_view joined
  after the derived census/projection quotes), 53 passed / 1 skipped, static 15.1 s + tests
  145.0 s = 163.0 s.
- `uv run python scripts/check_sizes.py --changed 9c079cb3b`: 0 over budget, 0 over ceiling.
- `uv run python scripts/static_delta.py --base 9c079cb3b`: PASS, 0 introduced.
- seam (`harness.py check --fail-on-seam --base 9c079cb3b`): no seam touches detected.
- `make walls-refresh`: sabotage re-read green 60/60 (60 BITE) at 39423e7a1 in 182.1 s;
  parameter-proofs 60.8 s and scenarios 5.6 s green at 2274b7344; parity 5e30d6b51.
  (A first refresh recorded a false 59/60 WRONG REASON because an orphaned `make sabotage` from
  a 120 s command-cap timeout was mutating zz_probe.py concurrently; the clean rerun above is the
  reading.)
- `make tip-audit ARGS=--require-tip`: 82/83, 1 red = lander-owned suite receipt stale
  (`make land-suite` at this tree; never run in a lane), 0 of 4 walls STALE.
- `make log-lint`: exit 2 pre-existing — 31 tracked historical logs lack ## LOG, all unchanged
  from base 9c079cb3b; this lane's log is not in the red list.
- `rederive.py` at the final clean commit: every pin matches this tree, report page unchanged,
  0 of 4 walls to re-read. `tip-audit --require-tip`: 82/83, 1 red (suite receipt), 0 of 4 STALE.

## Next command / handoff
- After lane/eval-loop-followups-1 lands, rewrite its leaderboard test to build its doc from
  `eval_sources.measure()/snapshot()` or the committed harness/perf/eval.json (test-only).
- `make verify-static-changed BASE=<new final5>` and re-run the lane's checks on any rebase.
