---
governs: backend/app/telemetry.py tools/test_visibility/lake.py tools/observe
verified: 2026-12-31
---

# Observability and telemetry

The Daily Tea uses two **separate embedded DuckDB stores** so local developers and self-hosters can inspect slow stages, API queries, and test flakiness without running Prometheus, Grafana, or an external tracing stack.

| Store | Purpose | Location | Owner & guide |
|---|---|---|---|
| **Runtime recorder** | API requests, compose stages, and resource samples from the running app | Per-worker DuckDB file + owner-only Unix socket | `backend/app/telemetry.py` (this page) |
| **Test-visibility lake** | CI/local test runs, durations, coverage, flakiness, and shadow impact selection | `.cache/tdt-visibility/visibility.duckdb` | `tools/test_visibility/lake.py` ([test visibility](testing-visibility.md)) |

## Runtime DuckDB recorder

`backend/app/telemetry.py` (`PerformanceRecorder`) captures local runtime timings without risking application availability:

- **Fixed schemas:** Writes only to `spans`, `product_spans`, and `resource_samples`.
- **Strict cardinality guardrails:** Records numeric `job_id`, allowlisted `stage` names, and route templates normalized through `_ROUTE` regexes — never raw URLs, query strings, item content, or secrets.
- **Bounded, non-blocking queues:** `_QUEUE_SIZE = 2048` and `_PRODUCT_QUEUE_SIZE = 8192`. If the recorder falls behind, excess events increment an explicit `dropped` counter instead of blocking the API or worker or exhausting memory.
- **Single-writer Unix socket:** Only the owning process opens the active DuckDB file; diagnostic clients query fixed reports over an owner-only `AF_UNIX` socket.
- **Local telemetry switch:** `TDT_LOCAL_TELEMETRY` is the only accepted master switch; the retired `TDT_TELEMETRY` is refused at startup. It is shared with the frontend web span switch ([test visibility](testing-visibility.md#configuration)).
- **File size bound:** `_MAX_BYTES = 64 MiB`.

## Test-visibility lake

`tools/observe` writes run manifests, per-test outcomes, and logs into `.cache/tdt-visibility/runs/` and ingests them into `visibility.duckdb`. It also copies runtime `spans` and `product_spans` incrementally using watermarks.

A missing, unreadable, or cancelled shard is recorded as `UNKNOWN` / `NOT RUN` (exit `2`), never as a green zero. See [test visibility](testing-visibility.md) for queries, configuration, and shadow-selector limits.

## Limits and caveats

- **Soft retention is experimental:** `backend/app/telemetry.py` explicitly warns: *"A soft retention budget is experimental; do not enable in production yet."*
- **Local / single-node scope:** Neither DuckDB store is a distributed tracing backend or a replacement for centralized log aggregation in multi-host production deployments.
- **No raw failure text:** Capture and ingest scrub sensitive values; artifacts carry structured codes and metadata, not raw content or secrets.
- **Note on retired doc:** An earlier verbose `docs/observability.md` was removed during the December 2026 doc cleanup; this page is the lean live replacement.
