# lane/telemetry-default-on — the recorder is on by default; the product's time is visible

**Where it started:** `origin/land/final5` = `7d95332c6`. Worktree `/tmp/wt-tel` (`git coworktree add`).

**What changed**
- Settings split into mixins to stay under the per-file size budgets (`config_telemetry.py`,
  `config_env.py`): `telemetry` (master switch, `TDT_TELEMETRY`, default true), `telemetry_dir`
  (`TDT_TELEMETRY_DIR`, legacy `TDT_PERFORMANCE_DIR`/`PERFORMANCE_DIR` via AliasChoices, default
  `<repo>/harness-local/performance`), `telemetry_kinds` (`TDT_TELEMETRY_KINDS`, default empty =
  all, validated by `telemetry_kinds.py` `parse_kinds`). `telemetry_on` is the single on/off
  predicate; the `TDT_` typo guard now knows declared aliases (`tdt_env_names`, `guard_env` AST).
- `telemetry.py` accepts `kinds`, skips a disabled kind's writer (silently, not as `dropped`), and
  the owner-socket report handler moved to `telemetry_report.py` (budget).
- Worker: `JobTelemetry` (`worker_telemetry.py`) replaces the three closures; `_refresh` and
  `_fetch_one` moved to `worker_refresh.py`; `_run_ingest` now passes `on_source`/`on_stage` for
  both the paper refresh and single-source fetch, and records `job` and `pictures` spans. Worker
  bootstrap recorder moved to `telemetry_boot.py`; HTTP middleware passes kinds and honours the
  master switch before importing telemetry.
- Lake: `spans` primary key now `(job_id, stage, source_id, ended_unix_ms)` (SCHEMA_VERSION 4);
  `schema_migrate.py` owns `ensure_schema`, column renames and guarded key rebuilds; sync and
  federation coalesce NULL `source_id` to `''`; `EMPTY_NOTES` moved to `reports_sql/empty_notes.py`
  with a `compose-stages` row. Compose mounts `performance-data` on `api` too and both use
  `TDT_TELEMETRY_DIR`. Dockerfile pre-creates `/app/harness-local/performance` `0700`.
- Docs in the same commit: design page (status Active + as-built/cost/limits), testing-visibility
  §3b/table/gaps, development-setup, `.env.example`, decisions.md ruling. Makefile no longer
  injects a telemetry dir (Settings owns the default; env still passes through).

**Recon that paid:** reading `size_budgets.json` before editing (every touched file is at its exact
budget, so growth required mixes/splits); reading `harness/core/guard_env.py` and
`scripts/tests/test_kit_receipts.py` (TDT alias awareness); lake `schema.py`/`federation.py`
(PK implies NOT NULL in DuckDB; old LAKE NULL source_ids need coalesce); `support.app_settings` /
`test_main` (default-on would write into the repo store during unrelated tests, so shared fixtures
disable it).

**Recon that did not:** searching `harness-local/agent-workflow/briefs` for blind-44's raw spans
(not stored); guessing DuckDB file size grows with 47 spans — it preallocates 512 KiB blocks, so
cost was measured by DuckDB CSV/Parquet exports instead.

**Dead end (price):** first default `.cache/telemetry` and lake fallback change, before the design
probe landed and named `harness-local/performance` as the path the host lake already reads; changed
back with the probe's direction (~10 min). Also `duckdb` PK attempt with NULL `source_id` failed
NOT NULL (2 min) — solved with NOT NULL PK + coalesce + rebuild.

**The one deletion I believe in:** the Makefile's `TDT_PERFORMANCE_DIR ?=` override and the
recorder closure trio in `_run_compose`; the default has one owner (`Settings`) and one adapter
class.

**What I could not find / not measured:** blind-44's exact 47-span stage breakdown; on-by-default
latency/CPU overhead on a live first edition (no worker/Postgres run here) — only storage bytes and
row counts measured; real HTTP traffic volume for sampling (provisional).

**Three lines for the next lane:** every code file in this tree sits at its recorded budget — read
`size_budgets.json` before editing and split into a mixin/module rather than compressing; DuckDB
file size has a 512 KiB floor, measure row bytes by export not `ls`; `TDT_PERFORMANCE_DIR` remains
a working alias but new code and docs say `TDT_TELEMETRY_DIR`.

**Estimates:** storage per 47-span issue (3,102 B CSV / 2,255 B Parquet) and 43,200/day resource
samples (1.40 MiB CSV) — *evidenced* (DuckDB export of the exact recorder schema); production
latency overhead — *unevidenced* (not run).

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-16T13:21:21-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add", "why": "worktree /tmp/wt-tel at origin/land/final5 7d95332c6"}
```
