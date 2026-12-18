# STATE — lane eval-loop-followups-2

**Status: in progress on branch `lane/eval-loop-followups-2` (no merge, no push).**
Base: origin/land/final5 @ 9c079cb3b. Worktree: /tmp/wt-elf2 (coworktree; .venv cloned from
/tmp/wt-elf1 via cp -cR because .worktreeinclude deliberately omits .venv).
Brief: harness-local/agent-workflow/briefs/eval-loop-followups-2.md.
Review: harness-local/agent-workflow/reviews/eval-loop-followups-1.json.

## Premise correction (measured at base 9c079cb3b)
- Item 3's test `scripts/tests/test_eval.py::test_leaderboard_ranks_per_unit_and_prints_share_only_with_a_parent`
  is **not on origin/land/final5**: lane/eval-loop-followups-1 (6b8577f6a) is not an ancestor of
  9c079cb3b (merge-base dc03238a2; only local lane/land-75 contains it). The renderer change it
  pins (`eval_render.print_leaderboard` ranked per unit; share only with a parent) is absent here
  too, so porting the test alone would red. Not duplicated; applies after followups-1 lands.

## Done
- Item 1: re-recorded `harness/perf/eval.json` with explicit `--journey-json` and the reviewed clean
  telemetry dir (`make eval ARGS="--bench-json harness/perf/bench.json --perf-dir /tmp/oee1-eval-perf-clean --journey-json harness-local/agent-workflow/records/studies/data/open-edition-eval-1/samples.json --record"`);
  PERF.md now states the shared-records requirement for re-recording. check-perf green.
- Item 2: `evidence/projection/census_classes_different.py` docstring names
  `census_classes_perf.PERF_CLASSES`; file stays 88/88 lines.

## Next command
- Run rederive at the final clean commit, then `make tip-audit ARGS=--require-tip`, `make log-lint`,
  `make verify-static-changed BASE=9c079cb3b`, sizes, static_delta, seam.

## Open question
- Whether the owner wants followups-1 merged into origin/land/final5 before item 3 is applied.

## Last thing that worked
- `make check-perf` green after the re-record: 5 journeys, 1 byte pin, 8 family shares.
