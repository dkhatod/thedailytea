# STATE — lane/perf-loop-a-stages-pass3

Base: `lane/perf-loop-a-stages-pass2` @ `0b72cfedc` (NOT in origin/land/final5 @ 90565a148).
Worktree: `/tmp/wt-pla3`.

## Done (pass2 review followups 1, 2, 3)
- 1: `families.py` dedupes `family_rows` per `(job_id, stage)` to `ended_unix_ms DESC`; reap fixture seeds two
  attempts' `compose.templates` + `compose.critic` rows and asserts n=1 / 300 / 60 % and n=1 / 150 / 30 %.
  Mutation dropping the dedupe -> red (n=2, 250 ms, 295 p95, 50 %). `families.py` stays 52/52.
- 2: `SourceSpans.source`/`source_stage` are `None` with no recorder (as `JobTelemetry.sink`), and
  `worker_refresh.py:104` / `services/refresh.py:87` read `time.monotonic()` only when `on_source is not None`.
  New `backend/tests/test_worker_ingest_telemetry.py` (73 lines, budget recorded): off path reads 0 ticks on both
  `_refresh` and `_fetch_one` branches; listening sanity passes. Mutations (always-bind callbacks; unconditional
  started read) -> red ([0.0, 0.0] / [0.0]).
- 3: `check_sizes.py` near-budget line prints `— 100 % is normal (a budget equals its size); next edit reddens`;
  `check_sizes_write.py` docstring states a written budget equals the file size, so 100 % is normal. Pass-1
  followup 5 alarm was a misread (stated in worklog §3). `test_size_near_budget` asserts the note; mutation -> red.
- Budgets/pins: `test_worker_ingest_telemetry.py` 73 (new), reap test 53 (was 57); `size_budgets.json` written;
  both 50-line pins recomputed to `74104087d455e13d2163768c3494675f8878e264671592c1eb03c8c15acee6fc`.
- `docs/testing-visibility.md` §3b names the per-family dedupe; `docs/concepts.md` re-derived (`_run_ingest` 2 -> 3).

## Checks so far (at 2ef06c77e)
- owning 45-test set green (2.94 s); mutations A-D red; `make verify-changed BASE=0b72cfedc` green (59 files,
  672 passed, 0 failed, 90 skipped, 103.8 s); `check_sizes --changed 0b72cfedc` 0 over budget/ceiling;
  `make verify-static-delta BASE=0b72cfedc` PASS; seam gate exit 0 no seam touches.

## Next command
Commit worklog + STATE + concepts; run `uv run python scripts/rederive.py` on the clean tree; commit derived;
`make tip-audit ARGS=--require-tip` (expect the 1 lander land-suite receipt red); append final LOG rows; final
`make verify-changed BASE=0b72cfedc` / checks at the final tip.

## Open question
`make verdict` not run (brief did not list it; pass2 recorded stacked-lane UNKNOWN escalations on worker.py
concurrency and reports_sql/families.py lake -> owner to rule on verify-fast).
