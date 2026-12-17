# STATE — lane/perf-loop-b-bench-followups

Branch `lane/perf-loop-b-bench-followups` off `lane/perf-loop-b-bench-pass3` = `24ddfbb1d`
(NOT in `origin/land/final5`). Worktree `/tmp/wt-plbf`. Worklog:
`evidence/worklogs/lanes/perf-loop-b-bench-followups.md`.

## Stack (this commit is the merge only)
Merged `lane/perf-loop-a-stages-pass2` (its 8 compose family stages, `backend/app/compose_families.py`)
into the bench lane so the bench can measure family shares. Conflicts were derived-only
(`STATE.md`, `docs/projection-layer-design.md`, `evidence/projection/census.json`,
`harness/report/report.{html,md}`, `scripts/reachable_pins.json`, `scripts/tip_stamps.json`) and were
resolved by taking the bench side; the pin cycle (`scripts/rederive.py`) is re-run at the final tip.

## Next command
`cd /tmp/wt-plbf && uv run pytest scripts/tests/test_compose_bench.py -q` — then implement the five
owner-agreed followups (record profile/workers, family shares, pool SELECT without `users`,
two post-fix repeats, design-deviation wording).

## Open question
Whether `families` shares come from the bench run's own `TDT_PERFORMANCE_DIR` spans (A's `on_stage`
callback writes stage spans) — to be checked against `harness/bin` telemetry span names.
