# First-edition performance telemetry

**Status:** Proposed. The implementation and its measured overhead do not yet exist.

## Outcome

An operator can ask a running worker why a first edition took as long as it did. The answer separates queue wait, source refresh, picture work, composition and persistence. It states incomplete data and does not mistake concurrent work for elapsed time. A later admin interface can consume the same report without direct access to the telemetry database.

## Boundaries

- The worker owns its DuckDB connection. A separate process cannot read the active file while the worker writes it. The operator CLI sends a bounded, fixed report request over an owner-only local interface; it does not run arbitrary SQL.
- Each worker owns its own files and local endpoint. A multi-worker or multi-host aggregator is not part of this design. Reports state which worker produced them.
- Telemetry is separate from the application Postgres database. In Docker, it requires a persistent volume writable by the non-root worker. A fresh volume mounted at an unprepared path in the existing image was root-owned and unwritable by UID 10001. A temporary image with a pre-created, UID-10001-owned directory allowed a fresh Docker-managed volume to be written. Provision and verify the mount in the shipped image; an existing volume or bind mount may need separate operator permission setup. It does not require a new container, public port or hosted service.
- The event contract is versioned and exportable. Performance events are not a replacement for edition provenance or a grant to collect product analytics.

## Evidence

Record monotonic duration and outcome for the job and its stages; correlate child spans with a job and parent. Capture source and stage counts, cancellations and failures, without content, secrets, raw URLs or exception messages. Trace source refresh, picture measurement and composition separately; record queue wait only when its timestamps are available and name its clock. Report missing or dropped events rather than inventing complete traces. For concurrent sources, show the slowest source and overlapping spans, not their sum as elapsed time.

Sample process CPU and resident memory during work. State process scope and sample intervals. Attribute neither worker CPU nor memory exactly to an individual concurrent job. Child-process and container measurements must be identified separately if implemented; unavailable measurements remain unavailable rather than being reported as zero.

## Collection and storage

Collection must not block or fail a compose job. Use a bounded queue, non-blocking submission and observable dropped-event counters. Only allowlisted, typed fields enter storage. The owner performs batched writes off the compose path. The live interface accepts fixed report requests with bounded response size and execution time, and restricts access to the local operator. It cannot expose item content or accept arbitrary queries.

Use a soft on-disk budget and retention, including active databases and journals. Retire old closed databases, stop recording near the budget or a minimum free-space reserve, and report the loss rather than affecting the paper. DuckDB writes and checkpoints can temporarily overshoot; this is not a filesystem-enforced quota. Cover crashes, restarts, stale endpoints, unwritable volumes, full disk, corrupt files and interrupted shutdown. Do not delete a database that is active or being queried. The exact budget and sampling defaults require measurement and documentation.

## Verification

1. A test fails before integration when a real compose consumer emits no correlated stage report; it passes after integration.
2. Query a running worker through the operator CLI without opening its active DuckDB file in another process. Verify restricted access and bounded responses.
3. Prove failed or slow telemetry, queue overflow and full disk cannot block or fail composition. Check counters and incomplete-report indicators.
4. Exercise cancellation, overlapping sources and process resource labels. Inject private content and secrets and assert that neither the store nor reports contain them.
5. Test retention and restart behavior with real DuckDB files, including journal and temporary space. Run the worker and CLI in the shipped non-root Docker image with a fresh volume.
6. Compare enabled and disabled telemetry on the same representative first-edition workload. Report latency, CPU, memory, disk use, loss and paper completeness; do not infer production overhead from synthetic microbenchmarks.

## Future analytics

A future analytics design must independently decide event purpose, user controls, consent where applicable, access, export and deletion. DuckDB and portable exports are implementation options, not a promise that product analytics shares this store or retention policy. An optional multi-host collector may be evaluated when there is a measured need.

Test visibility is another future consumer of DuckDB-based reporting. Test runners and the live worker must not open the same writable database: each run or owner needs its own file and lifecycle. Test artifacts may contain different sensitive data and need their own access and retention rules. Shared conventions and versioned exports can make cross-run analysis possible without merging these stores.
