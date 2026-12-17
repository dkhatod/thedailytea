# STATE — lane/perf-loop-a-stages-pass2

Base: `lane/perf-loop-a-stages` @ `f712804e6` (NOT in origin/land/final5 @ 8ed86c438, so the
lane branch is the base). Worktree: `/tmp/wt-pla2`.

## Last thing that worked
Red tests written and observed failing:
- `test_run_compose_without_telemetry_never_reads_the_stage_clock` — `_on_stage` is a function
  with telemetry=None (followup 3).
- `test_a_job_with_two_compose_spans_is_one_compose_job` — n=2, share 42.9 % instead of 1 / 60 %
  (followup 7).

`test_run_compose_reports_a_failed_outcome_for_each_family` is green today (the code exists);
its proof is the mutation that drops the failed call (followup 1).

## Next command
Implement: JobTelemetry owns the family accumulator (worker_telemetry.py) so worker.py does not
grow — worker.py is at 511/511 budget (a +1 line reddens `check_sizes --changed`), then the
families.py dedupe, then the import-linter strictness, then the doc trim.

## Open question
None blocking. Residual: the ingest/refresh path (`worker_refresh`) also binds non-None
`on_source` with telemetry off — out of scope for this pass, recorded in the worklog.
