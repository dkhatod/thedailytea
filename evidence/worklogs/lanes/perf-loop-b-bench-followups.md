# perf-loop-b-bench-followups — the bench records the machine and family shares, freezes no credential, and two post-fix repeats

Lane `lane/perf-loop-b-bench-followups` off `lane/perf-loop-b-bench-pass3` = `24ddfbb1d`
(not in `origin/land/final5`) in `/tmp/wt-plbf`. Stack: **merged** `lane/perf-loop-a-stages-pass2`
(commit `8599b992f`, conflicts derived-only — `STATE.md`, `docs/projection-layer-design.md`,
`evidence/projection/census.json`, `harness/report/report.{html,md}`, `scripts/reachable_pins.json`,
`scripts/tip_stamps.json` — taken from the bench side and re-derived at the final tip), so the
bench measures A's eight `compose.<family>` stages.

## 1 · The record shape after the followups (`harness/perf/bench.json`, `schema: tdt.bench.v2`)

New keys (all in `compose_bench_summary.build_record`):
- `profile` — the capacity profile name the run was on (`laptop-shared` / `laptop-solo` / `ci`),
  selected the way `pytest` selects it (`harness/core/capacity_profile.select_profile`).
- `workers` — the **resolved** width of the `auto` knob: every core, capped by the profile's
  `max_njobs` (`resolve_workers`), the same number xdist's `-n auto` is clamped to. The record
  carries the count, never the word `auto`.
- `cores` — what `auto` started from, so `workers` is readable when the rung names no width (`ci`).
- `families.<stage>.share_pct` — **100 × family median / compose median**, one decimal, the
  `reports_sql/families.py` arithmetic (the old `share` fraction key is gone: one key, one unit).
- `wall_s` is **gone** from the record: it is clock-derived and the record's docstring claimed
  "no clock-derived field". It stays in the per-run JSON
  (`harness-local/performance/bench/<label>.json`), which is the log, not the pin.

`validate_record` now refuses a record missing `profile` (non-empty string) or `workers`
(positive int), beside `n >= 5` and the 64-hex `pool_sha`.

## 2 · Pool hygiene: the freeze copies no credential

`compose_bench_pool.USER_COLUMNS = ("id", "timezone", "role", "onboarded_at")` and
`USER_SELECT` is built from it; the emitted `users` row carries `POOL_USERNAME = "tdt_bench_pool"`
and `POOL_PASSWORD_HASH = "!"`. The dev user's `username` and `password_hash` never reach
`pool.sql`. A fake-psycopg test
(`test_the_freeze_reads_no_username_or_password_hash_and_writes_no_credential`) records every SQL
statement the freeze runs and reads the emitted file, with no database.

Re-freeze: `pool.sql` did not exist anywhere on this machine before this lane (the gitignored
`harness-local/performance/bench/` was absent in the worktree and in the main checkout), so the
pool was frozen fresh from the dev DB with the narrowed SELECT — the "delete the old one" step had
nothing to delete. The new `pool_sha` is in the record and in the worklog numbers below; a pool
frozen before this change is **not** comparable (different `users` row, different digest).

## 3 · Two post-fix repeat runs (the tolerance basis for C's pin)

PENDING — filled by the bench runs.
