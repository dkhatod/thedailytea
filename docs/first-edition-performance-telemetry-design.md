# First-edition performance telemetry

**Status:** Active — on by default (owner ruling, 16 Dec 2026: "We want data, we want visibility into our product"). The recorder, the lake ingest and the `compose-stages` / `product-latency` / `n-plus-one` reports exist and are fed by the normal worker and API paths.

## As built

- **Master switch:** `Settings.telemetry` (`TDT_TELEMETRY`, default **true**). Off records nothing: no directory, thread, middleware or SQL listener. `TDT_TELEMETRY=false` or an empty `telemetry_dir` disables it.
- **Directory:** `Settings.telemetry_dir` (`TDT_TELEMETRY_DIR`), default `<repo>/harness-local/performance` — the path `lake._performance_dir` already falls back to, so the host lake picks spans up with no env var. The recorder creates it `0700` and refuses a symlink, foreign owner or group/other bits. Compose mounts `/var/lib/dailytea/telemetry` (0700, UID 10001) on **both** `api` and `worker` with `TDT_TELEMETRY_DIR` so they share one persistent store (a bare container uses `/app/harness-local/performance`).
- **Kinds selector:** `Settings.telemetry_kinds` (`TDT_TELEMETRY_KINDS`, default empty = all), comma list of `jobs` (`spans`), `http` (`product_spans`), `resources` (`resource_samples`). `backend/app/telemetry_kinds.py` owns the kind→table map; a future kind is a row there, not a new setting key.
- **Producers:** the HTTP middleware writes one `product_spans` row per request (`http_telemetry.enable_if_configured`, called by `main.py`). Compose jobs record `refresh`/`pictures`/`compose`/`persist`/`job` and per-source `source`/`fetch`/`store` spans (`worker.py::_run_compose`). Scheduled ingest records `job`/`pictures` and passes `on_source`/`on_stage` through `worker_refresh._refresh` / `_fetch_one`, so every source's `source`/`fetch`/`store` spans exist (`worker.py::_run_ingest`).
- **Fixed fields only:** job spans carry `job_id` (decimal only), `stage`, `duration_ms`, `outcome`, `source_id` (UUID for source stages), `ended_unix_ms`; request spans carry method, **route template** (never raw path or id), status, `duration_ms`, `query_count`, `rows_returned`, `response_bytes`, `ended_unix_ms`; resource samples carry timestamp, worker RSS, CPU percent, window. Content, secrets, URLs and exception text are refused or never collected.
- **Best-effort:** bounded queues (2048 job spans, 8192 request spans), non-blocking submission, a `dropped` counter, rotation at 8 MiB segments / 64 MiB directory budget / 32 archives / 256 MiB free reserve, 7 d local prune; the lake prunes spans at 90 d. Telemetry failures log one line and never fail a request or job.
- **Measured cost of on-by-default** (exact recorder schema, DuckDB export; representative row values, so exact bytes vary): one 47-span set (15 sources × `source`/`fetch`/`store` + `job` + `pictures` for a scheduled ingest; a 15-source **manual** compose job — the only compose that refreshes — records 49, 50 for a first edition with `pictures`; a scheduled compose does not refresh and records only `compose`/`persist`/`job` = 3 spans, 4 with `pictures`), UUID source ids, is **3,102 B CSV** (66 B/span) or **2,255 B Parquet**; 16 full sources (~50 spans) ≈ 3.3 KB. A product request span is **96 B CSV** (11 B Parquet). Resource samples dominate: every recorder — worker **and** API, both on by default — samples `resource_samples` every 2 s, so one writes **43,200 rows/day ≈ 1.40 MiB CSV** (0.21 MiB Parquet) at ~34 B CSV / ~5 B Parquet per row, and an API + worker host **86,400 rows/day ≈ 2.80 MiB CSV** (0.42 MiB Parquet). DuckDB allocates 512 KiB blocks, so one issue adds no visible file growth.
- **Reports:** `observe ingest` copies `*.duckdb` segments into `visibility.duckdb` incrementally by watermark. The lake `spans` primary key is `(job_id, stage, source_id, ended_unix_ms)` (schema version 4; concurrent sources in one millisecond never collide; existing lakes rebuild in place with NULL → `''`). `compose-stages`, `product-latency`, `n-plus-one` and `route-risk` read the lake; an empty page says it is not measured rather than fast.

## Outcome

An operator can ask a running worker why a first edition took as long as it did: queue wait, source refresh, picture work, composition and persistence are separate. It states incomplete data and does not mistake concurrent work for elapsed time. A later admin UI can consume the same report without direct DB access.

## Boundaries

- The worker owns its DuckDB connection. A separate process cannot read the active file while the worker writes it. The operator CLI sends a bounded, fixed report request over an owner-only local interface; it does not run arbitrary SQL.
- Each worker owns its own files and local endpoint. A multi-worker or multi-host aggregator is not part of this design. Reports state which worker produced them.
- Telemetry is separate from the application Postgres database. In Docker it uses the named `performance-data` volume at `/var/lib/dailytea/telemetry`, writable by UID 10001, created `0700` in the image.
- Performance events are not a replacement for edition provenance or a grant to collect product analytics.

## Evidence

Record monotonic duration and outcome for the job and its stages; capture source and stage counts, cancellations and failures, without content, secrets, raw URLs or exception messages. Show concurrent sources separately (slowest source, overlapping spans), never their sum as elapsed time. Sample process CPU and resident memory with scope and interval stated; attribute neither CPU nor memory exactly to one concurrent job. Missing or dropped events are reported, not invented.

## Collection and storage

Collection must not block or fail a compose job: bounded queue, non-blocking submission, observable drop counter, allowlisted typed fields only, owner does batched writes off the compose path. The live interface accepts fixed bounded requests from the local operator only. The on-disk budget is soft (active databases and journals included; DuckDB may overshoot while checkpointing) and reports loss rather than affecting the paper; cover crashes, restarts, stale endpoints, unwritable volumes, full disk, corrupt files and interrupted shutdown without deleting an active or queried database.

## What it cannot see yet

- **Queue wait and parent/child span ids** are not recorded (`job_id` and `source_id` only); overlap between concurrent sources is not rendered by a report yet.
- **No HTTP sampling:** every request appends a row (bounded by queue and rotation). High traffic fills the 64 MiB budget sooner and counts `dropped`; `TDT_TELEMETRY_KINDS=jobs` narrows to job spans.
- **One host / worker-process scope:** resource samples are the worker process, not a container or per-job attribution; multi-host aggregation is not built.
- **No browser timings**, no per-item timings, no content; the lake copy is periodic, so spans reach reports only after `observe ingest` and reports never open the active DuckDB.

## Verification

1. Tests prove the default directory is non-empty, private and writable; real scheduler/HTTP spans land in it; ingest passes `on_source`/`on_stage`; `observe ingest` copies spans into the lake and `compose-stages` / `product-latency` print real rows.
2. Query a running worker through the operator CLI without opening its active DuckDB file; verify restricted access and bounded responses.
3. Prove failed telemetry, queue overflow and full disk cannot block or fail composition; check `dropped` and incomplete-report indicators.
4. Exercise cancellation, overlapping sources and process resource labels; inject private content and secrets and assert neither store nor reports contain them.
5. Test retention and restart with real DuckDB files (journal and temporary space) and run worker and CLI in the shipped non-root Docker image with a fresh volume.
6. Compare enabled and disabled telemetry on one first-edition workload when scheduled.

## Future analytics

A future analytics design must independently decide event purpose, user controls, consent where applicable, access, export and deletion. DuckDB and portable exports are implementation options, not a promise that product analytics shares this store or retention policy. An optional multi-host collector may be evaluated when there is a measured need.
Test visibility is another future consumer of DuckDB-based reporting. Test runners and the live worker must not open the same writable database: each run or owner needs its own file and lifecycle. Shared conventions and versioned exports can make cross-run analysis possible without merging these stores.
