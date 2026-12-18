# STATE — lane eval-loop-followups-2-pass2

**Status: complete — residuals 1–3 done on the merged floor; final checks green except the
lander-owned suite receipt.**
Branch `lane/eval-loop-followups-2-pass2`, worktree /tmp/wt-elf2p2. Started from
lane/eval-loop-followups-2 @ 63f365f1c; merged origin/land/final5 @ 08386e4eb at 7a8a60f63.
No merge/push; land-suite/verify-fast/verify-full never run. Worklog:
`evidence/worklogs/lanes/eval-loop-followups-2-pass2.md` (## LOG + §10).

## Merge floor
- Conflicts: STATE.md, docs/projection-layer-design.md, evidence/projection/census.json,
  scripts/tip_stamps.json resolved to floor (derived); harness/perf/eval.json resolved to floor
  (followups-1 data + fixture rows) and re-recorded for residual 1.
- followups-1 is in the floor (eval_render.print_leaderboard per unit, share only with parent;
  fixture row field; leaderboard test present).

## Done
- **Residual 1 re-applied:** `harness/perf/eval.json` re-recorded with explicit
  `--journey-json harness-local/agent-workflow/records/studies/data/open-edition-eval-1/samples.json`
  against /tmp/oee1-eval-perf-clean + harness/perf/bench.json; only command + commit changed
  (rows, pin baselines, clean span n identical to floor). PERF.md shared-records note retained;
  leaderboard line now says ranked per unit, share printed only under a parent.
- **Residual 2 re-verified:** census_classes_different.py docstring names
  census_classes_perf.PERF_CLASSES and view/one-off rows; 88/88 lines.
- **Residual 3 done:** test_leaderboard_ranks_per_unit_and_prints_share_only_with_a_parent reads
  committed harness/perf/eval.json and derives per-unit ranking, cross-unit exclusion and
  parent-only share from production rows. Red-first mutations: bare share exit 1, wrong unit
  grouping exit 1; restored green exit 0.
- **Derived/rederive:** tracked worklog changed census tip-audit 174->176 and projection quotes
  (298c77a61); wall stamps refreshed detached at 298c77a61 (0a2d20ed3).

## Final checks
- Owning tests (test_eval*, test_check_perf*, test_census_classes*): 42 passed in 0.27 s.
- `make check-perf`: green — 5 journeys, 1 byte pin, 8 family shares within pin.
- `make verify-changed BASE=08386e4eb`: green — 6 of 902 test files selected, 65 passed /
  1 skipped, static 9.0 s + tests 113.9 s = 124.8 s (run detached).
- `check_sizes --changed 08386e4eb`: 2 changed files, 0 over budget, 0 over ceiling.
- `static_delta --base 08386e4eb`: PASS, 0 introduced in ruff/format/pyrefly/sizes.
- seam (`harness.py check --fail-on-seam --base 08386e4eb`): no seam touches detected.
- Walls detached: sabotage 64/64 guards bit 211.3 s; parameter-proofs 17/17 60.2 s; scenarios
  49 cases 7.2 s; parity kept — all green at 298c77a61.
- `tip-audit --require-tip`: 86/87, 1 red = lander-owned suite receipt stale (no lane
  land-suite), 0 of 4 walls STALE, tree clean at 0a2d20ed3.
- `rederive.py`: every pin matches this tree, report page unchanged, 0 of 4 walls to re-read
  (final clean-tree run after the last commit in the lane report).
- `log-lint`: this log green after adding the observed lane-start row; 1 pre-existing red
  verify-changed-plugin-edges-1.md unchanged from 08386e4eb.

## Next command / handoff
- Re-recording harness/perf/eval.json requires the shared records dir; pass `--journey-json`
  explicitly and use a clean telemetry dir (`/tmp/oee1-eval-perf-clean`).
- Leaderboard test derives order/share from committed eval.json, so values can re-record without
  breaking it; unit/parent structure is the contract.
- Adding tracked worklog files moves census tip-audit; run rederive at the final commit and
  refresh stale walls detached (never kill mid-sabotage).
