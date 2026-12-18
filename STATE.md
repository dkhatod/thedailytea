# STATE — lane eval-loop-followups-2-pass2

**Status: in progress — floor merged, residuals 1–3 applied, final checks/rederive pending.**
Branch `lane/eval-loop-followups-2-pass2`, worktree /tmp/wt-elf2p2. Base: lane/eval-loop-followups-2
(63f365f1c) merged with origin/land/final5 @ 08386e4eb at 7a8a60f63. No merge/push; never
land-suite/verify-fast/verify-full.

## Done
- **Merge floor:** conflicts in STATE.md, docs/projection-layer-design.md,
  evidence/projection/census.json, scripts/tip_stamps.json resolved to floor (derived); eval.json
  resolved to floor (followups-1 data + fixture rows, re-recorded below).
- **Residual 1 re-applied:** `harness/perf/eval.json` re-recorded with explicit
  `--journey-json harness-local/agent-workflow/records/studies/data/open-edition-eval-1/samples.json`
  against /tmp/oee1-eval-perf-clean + existing bench.json; only command + commit changed, data
  identical to floor. PERF.md shared-records note kept; leaderboard line now says ranked per unit,
  share only under a parent.
- **Residual 2 held:** census_classes_different.py docstring names census_classes_perf.PERF_CLASSES
  and view/one-off rows; 88/88 lines.
- **Residual 3 done:** test_leaderboard_ranks_per_unit_and_prints_share_only_with_a_parent reads
  the committed harness/perf/eval.json and derives per-unit order + parent-only share assertions;
  bare-share and wrong-unit mutations red (exit 1), restored green (exit 0).

## Next command
- Commit worklog + STATE, run `uv run python scripts/rederive.py` detached to fold census/projection
  quotes for the worklog, commit derived, then verify-changed BASE=08386e4eb, seam, tip-audit,
  log-lint, rederive at FINAL commit.

## Last thing that worked
- Owning tests 42 passed; make check-perf green; check_sizes 0 over; static_delta PASS.
- Commit 164b822c6 (eval.json explicit journey-json + rewritten leaderboard test + PERF.md).
- First verify-changed red: stale census (worklog record 174->175) + E501 wrapped; census reverted
  for rederive.
