# First-edition performance telemetry

**TL;DR.** Telemetry is on by default (`TDT_TELEMETRY`, dir `harness-local/performance`); off
records nothing. Job spans carry worker stages and the eight `compose.<family>` rows (one per
family per compose job, `app/compose_families.py`); request spans carry route template and
timings. `observe ingest` copies DuckDB segments to the lake; `compose-stages`,
`compose-families`, `product-latency`, `n-plus-one`, `route-risk` read it.

**Status:** Active — on by default (owner ruling, 16 Dec 2026). The recorder, lake ingest and the reports above are fed by the normal worker and API paths.

## As built

- **Master switch:** `Settings.telemetry` (`TDT_TELEMETRY`, default **true**). Off records nothing: no directory, thread, middleware or SQL listener. `TDT_TELEMETRY=false` or an empty `telemetry_dir` disables it.
- **Directory:** `Settings.telemetry_dir` (`TDT_TELEMETRY_DIR`), default `<repo>/harness-local/performance` — the path `lake._performance_dir` already falls back to. The recorder creates it `0700` and refuses a symlink, foreign owner or group/other bits. Compose mounts `/var/lib/dailytea/telemetry` (0700, UID 10001) on **both** `api` and `worker` with `TDT_TELEMETRY_DIR`.
- **Kinds:** `Settings.telemetry_kinds` (`TDT_TELEMETRY_KINDS`, empty = all): `jobs` (`spans`), `http` (`product_spans`), `resources` (`resource_samples`); `telemetry_kinds.py` owns the map.
- **Producers:** the HTTP middleware writes one `product_spans` row per request (`http_telemetry.enable_if_configured`, called by `main.py`). Compose jobs record `refresh`/`pictures`/`compose`/`persist`/`job` and per-source `source`/`fetch`/`store` spans (`worker.py::_run_compose`). Scheduled ingest records `job`/`pictures` and passes `on_source`/`on_stage` through `worker_refresh._refresh` / `_fetch_one` (`worker.py::_run_ingest`). The curated composer times its eight families (facts, editorial, arrangements, templates, crowns, axes_trials, settle_pinned, critic) where work is already wrapped, reports `on_stage(name, ms)`, and the worker emits one aggregated `compose.<family>` row each per compose job via `JobTelemetry.stages` — never per call; product code imports no telemetry.
- **Fixed fields only:** job spans carry `job_id` (decimal only), `stage`, `duration_ms`, `outcome`, `source_id` (UUID for source stages), `ended_unix_ms`; request spans carry method, **route template** (never raw path or id), status, `duration_ms`, `query_count`, `rows_returned`, `response_bytes`, `ended_unix_ms`; resource samples carry timestamp, RSS, CPU percent, window. Content, secrets, URLs and exception text are never collected.
- **Best-effort:** bounded queues (2048 job spans, 8192 request spans), non-blocking submission, a `dropped` counter, rotation at 8 MiB segments / 64 MiB directory budget / 32 archives / 256 MiB free reserve, 7 d local prune; the lake prunes spans at 90 d. Telemetry failures log one line and never fail a request or job.
- **Measured cost, on by default** (DuckDB export): one 47-span set (15 sources × `source`/`fetch`/`store` + `job` + `pictures` in a scheduled ingest; a 15-source **manual** compose — the only compose that refreshes — records 49, 50 with `pictures`; a scheduled compose records `compose`/`persist`/`job` = 3) is **3,102 B CSV** (66 B/span) or **2,255 B Parquet**; 16 full sources (~50 spans) ≈ 3.3 KB; a product request span is **96 B CSV** (11 B Parquet). Resource samples dominate: every recorder (worker **and** API) samples every 2 s — one writes **43,200 rows/day ≈ 1.40 MiB CSV** (0.21 MiB Parquet) at ~34 B CSV / ~5 B Parquet per row; API + worker host **86,400/day ≈ 2.80 MiB CSV** (0.42 MiB Parquet). DuckDB's 512 KiB blocks hide one issue's growth.
- **Reports:** `observe ingest` copies `*.duckdb` segments into `visibility.duckdb` incrementally by watermark. The lake `spans` primary key is `(job_id, stage, source_id, ended_unix_ms)` (schema version 4; concurrent sources in one millisecond never collide; existing lakes rebuild in place with NULL → `''`). `compose-stages`, `compose-families` (per family over the last N compose jobs: n, median, p95, share % of the compose median, worst first; nested phases, not a partition), `product-latency`, `n-plus-one` and `route-risk` read the lake; the recorder's allow-list (`telemetry_stages.py`) refuses any stage outside the fixed vocabulary. An empty page says it is not measured rather than fast.

## Outcome

An operator can ask why a first edition took as long as it did: queue wait, source refresh, picture work, composition and persistence are separate, incomplete data is stated, and concurrent work is never read as elapsed time.

## Boundaries

- The worker owns its DuckDB connection; no separate process reads the active file while the worker writes it. The operator CLI sends fixed bounded report requests over an owner-only local interface, never arbitrary SQL. Reports state which worker produced them; multi-worker/multi-host aggregation is not part of this design.
- Telemetry is separate from Postgres. In Docker it uses the `performance-data` volume at `/var/lib/dailytea/telemetry`, writable by UID 10001, `0700` in the image. These events are not edition provenance or a grant to collect product analytics.

## Evidence

Record monotonic duration and outcome per job and stage; capture source/stage counts, cancellations and failures, never content, secrets, raw URLs or exception text. Show concurrent sources separately (slowest source, overlapping spans), never their sum as elapsed time. Sample CPU and resident memory with scope and interval stated; attribute neither exactly to one job. Missing or dropped events are reported, not invented.

## Collection and storage

Collection must not block or fail a compose job: bounded queue, non-blocking submission, observable drop counter, allowlisted typed fields, owner does batched writes off the compose path. The on-disk budget is soft (active databases and journals included; DuckDB may overshoot while checkpointing); cover crashes, restarts, stale endpoints, unwritable volumes, full disk, corrupt files and interrupted shutdown without deleting an active or queried database.

## What it cannot see yet

- **Queue wait and parent/child span ids** are not recorded (`job_id` and `source_id` only); overlap between concurrent sources is not rendered by a report yet.
- **No HTTP sampling:** every request appends a row; high traffic fills the 64 MiB budget sooner (`dropped`); `TDT_TELEMETRY_KINDS=jobs` narrows to job spans.
- **One host / worker-process scope:** resource samples are the worker process, not per-job attribution; multi-host aggregation is not built.
- **No browser timings**, no per-item timings, no content; the lake copy is periodic, so reports see spans only after `observe ingest` and never open the active DuckDB.

## Verification

1. Tests prove the default directory is non-empty, private, writable; real scheduler/HTTP spans land in it; ingest passes `on_source`/`on_stage`; `observe ingest` copies spans and `compose-stages` / `compose-families` / `product-latency` print real rows.
2. Query a running worker through the operator CLI without opening its active DuckDB file; verify restricted access and bounded responses.
3. Prove failed telemetry, queue overflow and full disk cannot block or fail composition; check `dropped` and incomplete-report indicators.
4. Exercise cancellation, overlapping sources and resource labels; inject private content and secrets and assert neither store nor reports contain them.
5. Test retention and restart with real DuckDB files and run worker and CLI in the non-root Docker image with a fresh volume; compare enabled and disabled telemetry on one first-edition workload.

## Future analytics

A future analytics design must independently decide event purpose, user controls, consent, access, export and deletion; DuckDB and portable exports are options, not a promise that product analytics shares this store or retention. Test visibility is another consumer of DuckDB reporting: each runner or worker needs its own file and lifecycle, never one shared writable database.
