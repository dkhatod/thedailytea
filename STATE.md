# STATE — lane/perf-loop-a-stages-pass2

Base: `lane/perf-loop-a-stages` @ `f712804e6` (NOT in origin/land/final5 @ 8ed86c438).
Worktree: `/tmp/wt-pla2`.

## Done (followups 1, 2, 3, 4, 5, 7 of reviews/perf-loop-a-stages.json)
- 1: `test_run_compose_reports_a_failed_outcome_for_each_family` — mutation (drop the branch) → red.
- 2: `pyproject.toml` contract strict (`allow_indirect_imports = false`, `app.telemetry_kinds` dropped);
  falsified by putting `telemetry_kinds` back (BROKEN on app.config's indirect chain).
- 3: `JobTelemetry.sink` is `None` with no recorder; `collect`/`totals(outcome)` own the per-job sum, so
  `worker.py` shrank 511 → 507 instead of growing (worker.py is 511/511 and `--write` refuses a raise).
- 4: design doc 8173 B → 8090 B (102 B under the 8 KB read cut) while adding `sink`/`totals`.
- 5: splits instead of budget raises: `test_worker_compose_telemetry.py` (new), 
  `test_visibility_report_compose_families_reap.py` (new), `families.py` back to 52/52,
  `size_budgets.json` + `test_check_sizes_write_tree.py` pins re-recorded.
- 7: `families.py` dedupes the window per `job_id` (`DISTINCT ON (job_id) ... ended_unix_ms DESC`);
  seeded fixture test; mutation (drop the dedupe) → red.

## Last thing that worked
`make verify-changed BASE=f712804e6` green (406 passed, 0 failed, 84 skipped, 68.4 s);
`verify-static-delta` PASS; seam gate exit 0; `make verdict BASE=f712804e6` exit 2 UNKNOWN (2 declared-list
escalations → verify-fast, owner to rule).

## Next command
Commit the worklog, run `uv run python scripts/rederive.py` on the clean tree, commit the derived files,
`make tip-audit ARGS=--require-tip`, then the report.

## Open question
`make verdict` cannot say SAFE for a stacked lane: worker.py is on the concurrency escalation list and any
`reports_sql/*` file on the lake list. Both name `make verify-fast`, which a lane must not start.
