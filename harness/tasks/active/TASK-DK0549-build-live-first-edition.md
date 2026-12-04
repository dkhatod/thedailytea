---
id: TASK-DK0549
title: "Build live first edition performance telemetry"
owner: "Dhruv Khatod"
branch: ""
base: "710ebc68680996a450ce4ba4e2459019c23af96e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-04"
updated: "2026-12-04"
---

## Goal

Provide live, bounded, queryable first-edition performance telemetry without blocking composition or exposing content.

## Non-goals

Do not build a product analytics platform, dashboard, shared database server or public SQL endpoint.

## Definition

- **Assumptions and readings:** DuckDB is the local analytical store; one worker process owns each database. CPU and memory are process-level measurements.
- **Questions asked:** The owner chose local and Docker, DuckDB, live queries, and delegated the initial query interface; use an operator CLI with fixed reports.
- **Beyond the ask:** Measure instrumentation overhead, dropped events, storage bounds, privacy and paper completeness; make events portable for later analytics.
- **Raw material:** Worker, refresh and compose call paths, Docker image and compose configuration, DuckDB concurrency documentation, real first-edition workload.
- **Method and tools:** Test-first implementation, monotonic spans, bounded asynchronous recording, resource sampling, local IPC and independent real-consumer checks.
- **Independent proof:** Failing-first boundary tests, live CLI against running worker, retention and fault tests, Docker checks and comparison with telemetry disabled.
- **Rewritten ask:** Provide privacy-safe live answers about the first edition critical path and resource use, bounded in disk and overhead, without extra services or blocking the newspaper.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** An operator queries a running worker for first-edition timings without stopping composition.
- **Plausible failure:** DuckDB file locking, a blocked telemetry writer, resource misattribution, or unbounded storage silently breaks the reader or report.
- **Falsifier:** Run a worker and live CLI concurrently, inject failed/slow storage, prove no sensitive fields, verify disk cap and compare the same workload with telemetry disabled.

## Plan
1. Establish DuckDB single-owner and report transport boundaries.
2. Write failing consumer and storage safety tests, then implement the minimal live pipeline.
3. Verify the real worker, Docker persistence, data bounds, resource labels and overhead.

## Progress
- 2026-12-04: DuckDB 2.0.1 local subprocess experiment confirmed a read-only process fails to open a database held by a writer. Design requires owner-served reports.
- Worker startup supports `TDT_PERFORMANCE_DIR`; Docker Compose enables it with a private named volume. An opt-in native worker is needed for the current local deployment.
- A temporary Docker image passed a simulated first-edition worker/recorder/CLI probe with fetch, store, source, refresh, pictures, compose, persist and job spans and one worker resource sample.
- Scoped tests passed; the full fast gate stopped on ten unrelated curated formatting files. A wider test also found an unrelated curated failure-code mismatch.
- Live first-edition trace and real-world overhead remain unproved; ask the owner to restart their native worker with the telemetry directory and generate a first edition.
- Docker became available. A fresh volume at an unprepared path was root-owned; a temporary image with a pre-created directory owned by uid 10001 allowed writes to a fresh Docker-managed volume. This does not prove existing volume or bind-mount permissions.
- Recorded the proposed contract and falsifiers in `docs/first-edition-performance-telemetry-design.md`. A synthetic 10,000-event local trial used 1.67 seconds and about 28 MiB extra process RSS; it is not a Docker or end-to-end measurement.

## Recall
### 2026-12-04T18:01:49+00:00 deployment: INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
- `make dev-worker` now enables a private local telemetry directory. Real settings validation accepts the variable. An isolated real launcher served a report socket (0700 directory, 0600 socket); 84 focused tests passed.
- `make verify-fast` remains blocked by 10 unrelated formatting files. A real first-edition trace remains unproved.

<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| <one sentence a reader would recognise> | `<exact command>` or `path/to/artifact.json` -> `<field>` | <the number or the pass count> | <what this does not cover> |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
