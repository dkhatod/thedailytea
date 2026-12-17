# STATE — lane perf-loop-a-stages (perf loop A: 8 compose family stages + `compose-families`)

Branch `lane/perf-loop-a-stages` in `/private/tmp/wt-pla`, from `origin/land/final5` (`8abaa7ce6`)
with `lane/telemetry-chain-pass2` merged `--no-ff` (`aac8ffffc`, reviewed clean). Worklog goes to
`evidence/worklogs/lanes/perf-loop-a-stages.md`.

## What is in the tree

- `backend/app/compose_families.py`: the eight fixed family stage names (`compose.facts` … `.critic`)
  and the `OnStage = Callable[[str, int], None]` callback shape.
- `backend/app/telemetry_stages.py`: the recorder's closed stage allow-list (`telemetry.py` imports it);
  `compose.*` family names come from `compose_families`.
- Seam: `worker.py` collects `on_stage(name, ms)` into `families` and calls
  `JobTelemetry.stages(families, outcome)` (`worker_telemetry.py`, split from
  `worker_source_telemetry.py`); `ComposeService(..., on_stage=...)` → `CuratedComposeService.run`
  → `compose_plans`; `curated/flow/stage_timer.py` owns `timed` + `StageTotals` (one aggregated
  `on_stage` call per family per compose job).
- Report: `compose-families` in `reports_sql/families.py`, collected by `product.py` (n-plus-one split
  to `n_plus_one.py`), EMPTY_NOTES row in `_catalogue.py`.
- Imports: pyproject contract "Product code never imports telemetry" (direct imports forbidden).
- Splits done to stay under recorded size budgets: worker_boot, compose_result, curated_facts,
  arrange_compat, book_furniture, worker_source_telemetry, n_plus_one, families.
- Tests: `backend/tests/test_telemetry_stages.py` (8 passed incl. seam), 
  `harness/tests/test_visibility_report_compose_families.py` (4? all passed), stability lake row added.

## Last thing that worked

Owned tests green: `backend/tests/test_telemetry_stages.py` + `test_performance_telemetry.py` +
`test_telemetry_ingest.py` + `test_telemetry_source.py` + `test_curated_desk_forms.py` +
`test_curated_j5_judge.py` + `test_curated_compose_settle.py` = 46 passed; visibility report tests
118 passed; `scripts/tests/test_projection_census.py` 10 passed after §6 update.

## Next command

Commit this tree, then `make concepts ARGS=--write`, `uv run python scripts/check_sizes.py --write`,
`uv run python scripts/rederive.py` (clean tree → report/stamps), update test_check_sizes_write_tree
pins, run checks (`make verify-changed BASE=aac8ffffc`, check_sizes --changed, static delta, seam,
`make tip-audit ARGS=--require-tip`), write worklog, commit, report.

## Open question

None blocking; `make tip-audit --require-tip` suite receipt is the lander's red (tree moved).
