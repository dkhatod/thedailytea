# Architecture: The Daily Tea

The shape of the system: boundaries, invariants and the path from a source to a printed, immutable edition. [Product](product.md) owns the reader model; [data model](data-model.md) owns stored invariants; [auth and API](auth-and-api.md) owns the API contract; [composition engine](composition-engine.md) owns the printed paper.

## Principles

1. **Finite.** An edition has an end and says so. No infinite scroll or live widgets.
2. **Transparent.** Editorial choices keep structured reasons `{kind, code, params}`; an exclusion with a reason is distinct from material never seen.
3. **Composed, not streamed.** Pages are laid out before reading and frozen into the edition; the reader never re-paginates, so an old edition renders as it did.
4. **Reader-directed.** Follow, file and set priorities per paper; typographic/editorial choices belong to style data unless they are reader settings.
5. **Fail small.** A failing source degrades its own slot; it never fails a run, an edition or another user.
6. **Self-hostable, no lock-in.** Plain PostgreSQL, own auth, no required third-party service; hosted vendors sit behind interfaces.
7. **Extensible by data.** New sources, desks and style features are additive through seams, not engine rewrites.
8. **Lean.** Few dependencies; no speculative framework.

## System shape

| Component | Role |
|---|---|
| `frontend/` (SvelteKit + Svelte) | Product pages, reader, notebook, proxies browser calls to the internal API; never touches the database. |
| `backend/app/api/` (FastAPI) | Auth, CRUD, onboarding, compose requests; thin routes calling services. |
| `backend/app/platform/` | Shared platform services: the RFC 9457 error kernel and request ids; no business logic. |
| `backend/app/services/` + `repositories/` | Orchestration and the only SQL; repository scoping follows the root contract in [AGENTS.md](../AGENTS.md). |
| `backend/app/core/` | Pure helpers, auth primitives, plugin host, picture models, retention registry. |
| `backend/app/curated/` | The curated composition engine: facts, editor, flow, styles, critic, contracts. |
| `backend/app/worker*.py` + Postgres queue | Scheduled source refresh and compose jobs with typed `jobs.error`, fair bounded `SKIP LOCKED` claims (one running job per user by default), bounded jittered retry/deadline, stop-aware capped ticks, claim-fenced publication and ingest, admission backpressure, plus the `job_requests` 24-hour replay and cancel fences owned by `backend/app/api/v1/jobs.py`; queue health is a read-only service/ops query; the worker has no HTTP surface; one worker per database. |
| `backend/migrations/` (single baseline, PostgreSQL 17) | One hand-reviewed `0001_baseline` migration owns DDL and triggers; a Core metadata catalog in `backend/app/models/` declares every live table as plain `Table` definitions and drift tests compare both. Migrations use the direct URL and an advisory lock. |
| `plugins/` | Operator-installed source plugins importing only the standalone plugin SDK (`thedailytea_sdk.sdk` and its helpers); network via `ctx.http`. |
| `scripts/`, `harness/`, `tools/` | Gates, generators, probes, harness primitives and the product test-visibility tool (`tools/test_visibility/`, `tools/observe`); [tooling](tooling.md). |

Compose containers: bundled Postgres, API, worker and web under the `app` profile; migrations run as an explicit one-shot `migrate` profile step and `/readyz` (database plus migration head) gates API/worker/web start. `python -m app.ops` is a CLI, not a service. Deployment and exposure: [self-host and operators](../README.md#self-host-with-docker).

## Boundaries and invariants

- **Browser → SvelteKit → internal FastAPI.** No CORS; FastAPI is internal-only behind the proxy. Logging and privacy rules are owned by [AGENTS.md](../AGENTS.md).
- **Backend owns all database access.** View/query scoping and foreign-resource responses follow the root contract in [AGENTS.md](../AGENTS.md).
- **History is immutable.** Edition and item-version immutability follows the root contract in [AGENTS.md](../AGENTS.md).
- **Plugins stay behind the SDK boundary** ([plugins](plugins.md)): no app internals, no database, network via `ctx.http`.
- **Editorial choices are reasoned.** The root reason contract lives in [AGENTS.md](../AGENTS.md) and [the one law](composition-engine.md#the-one-law).
- **Editions are the sole publication writer.** Compose captures owned inputs and computes plans outside the database; one final locked transaction rechecks the decision, lease and number, writes the edition bundle and enqueues ingest, retrying stale work at most 3 times. The artifact manifest stays reference-only until Stage 2 publication integrity.
- **One canonical owner per fact.** Module import boundaries are enforced by `pyproject.toml` `[tool.importlinter]` (20 contracts, including the seven-package DAG below); seams by [extension seams](extension-seams.md); file size budgets by `scripts/check_sizes.py`.
- **Evidence over intent.** Code, config, tests and generated artifacts are truth; proposals are marked and not built. The legacy composer and `backend/app/composition/` are deleted; the curated engine is the one composition path. Retention is policy; account erase follows `app.services.account_erase.ERASE_ORDER` (no anonymous keepsake).

## Logical packages (split-ready)

The repo stays one tree; seven logical packages have one import root and one declared direction so a future split is a directory move plus a version pin, not a rewrite. Edges are enforced by the `pyproject.toml` `[tool.importlinter.contracts]` named "Logical package DAG: ..." and by `scripts/ext.py check`; a new package or test root names its owner here.

| Package | Paths / import root today | Public surface | Depends on | Tests owned |
|---|---|---|---|---|
| `contracts` | `backend/app/curated/contracts/` (`app.curated.contracts`) | Pure pydantic facts, page plan/wire, style/pack/procedural, plugin facts, schedule, picture tones and mask constants | stdlib + pydantic only | `backend/tests` files importing only `app.curated.contracts`; `fixtures/edition_manifest/` |
| `compiler` | `backend/app/curated/{facts,editor,typeset,flow,critic,styles,runtime}` + `identity.py`, `style_packs.py`, `errors.py` | Facts, editor, flow plan/wire/reasons, style/pack loader, composition identity builders | `contracts` | `backend/tests` pure curated engine tests; `curated_fixture/` |
| `sdk` | `backend/thedailytea_sdk/` (`thedailytea_sdk`) | `sdk`, `feedparse`, `feedpages`, `fullstory`, `recipe`, `budget`, manifest/errors | stdlib + allowed libraries; no app/tools/harness | `backend/tests` importing `thedailytea_sdk`; `fixtures/quality_plugins/` |
| `plugins` | `plugins/*` | `plugin.toml` + `config.schema.json` + README + `<id>/__init__.py` | `sdk` only (`scripts/ext.py check` + package DAG tests) | `plugins/*`, `backend/tests/fixtures/plugins/`, `scripts/tests/test_ext*.py` |
| `backend` | `backend/app/` remainder (`api`, `services`, `repositories`, `models`, `core`, `fetch`, `platform`, `onboarding`, `schemas`, `plugins/` host, top-level config/db/main/worker) | ASGI app, worker, migrations, API, plugin host | `contracts`, `compiler`, `sdk` | remaining `backend/tests` (API/services/repos/core/db) |
| `web` | `frontend/` | SvelteKit reader, `/api` proxy, generated contract artifacts | contract artifacts + backend over HTTP; no Python | `frontend/tests/`, `frontend/src/**/*.test.ts` |
| `packs` | `backend/app/curated/packs/` | Data-only pack folders (manifest, rows, preview, README); loader lives in `compiler` | `contracts` data only; no Python modules | pack fixtures and `scripts/tests/test_compose_ext*.py` |

**Package test ownership map.** Every product test has one primary owner package; `scripts/`, `harness/` and `tools/` own their tooling tests (and `scripts/tests/test_ext*.py` is plugin-owned) and call public entrypoints. `backend/tests/test_*.py` is classified by its product imports: only `app.curated.contracts` -> `contracts`; other `app.curated` -> `compiler`; `thedailytea_sdk` -> `sdk`; any backend app layer (including `app.plugins` host) -> `backend`; no product import -> `backend`. `backend/tests/test_package_dag.py` fails when a test file has no owner, a logical package row is missing, or a plugin imports outside the SDK.

## Flow

**Persistence conventions:** one SQLAlchemy Core `MetaData` catalog in `app/models/` declares every live table as plain `Table` definitions (no ORM); the single baseline migration owns DDL and triggers; drift tests compare both to the live catalog. Raw `text()` is reserved for SQL Core cannot express (`FOR UPDATE`, `DISTINCT ON`); one repository module per aggregate split into Read and Write classes.

A source plugin yields items into `items`/`item_versions`; the worker refreshes sources and calls `services/compose.py` / `curated_compose.py`; facts build from stored versions, the editor plans, the flow settles and pours pages into a per-frame `PagePlan`, and publication inserts an immutable edition with plans, stored reader wire and artifact manifest in one transaction. Opening an edition reads the frozen publication, checks ownership first and dispatches the stored presentation version. Details: [composition engine](composition-engine.md), [request flows](user-flows.md), [data model](data-model.md), [migrations](migrations.md).

## Deep dives

| Subsystem | Doc | What it covers |
|---|---|---|
| Vision & cut-out pipeline | [Vision pipeline](vision-pipeline.md) | 4 local CPU ONNX pipelines, subprocess-isolated matting (13.6 GB RSS), memory admission, budgets, WebP cache, and fallbacks |
| Job queue & publishing | [Jobs and publishing](jobs-and-publishing.md) | Fair `SKIP LOCKED` claims, lease fencing, optimistic publish, 10 `guard_append_only()` triggers, idempotency, and backpressure |
| Fetch security & boundaries | [Security and isolation](security-and-isolation.md) | Socket-level DNS/IP pinning, Chromium route interception, `stealth` vs `safe` policy, 20 `import-linter` contracts, and 404 isolation |
| Telemetry & diagnostics | [Observability](observability.md) | Runtime DuckDB recorder (Unix socket, bounded queues, experimental retention) vs the [test-visibility lake](testing-visibility.md) |
