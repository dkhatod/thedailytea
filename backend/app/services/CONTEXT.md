# Subsystem: services — orchestration and the persistence boundary

Last verified against: 90565a148 (2026-12-17)
Relevant code: `backend/app/services/scheduler.py` · `backend/app/services/jobs.py` · `backend/app/services/job_lifecycle.py` · `backend/app/services/ingest.py` · `backend/app/services/curated_compose.py` · `backend/app/services/edition_writer.py` · `backend/app/services/editions.py` · `backend/app/services/reader.py` · `backend/app/services/sources.py`

## Key contract/invariants
- Entry points (`backend/app/api/`, `backend/app/main.py`, `backend/app/worker.py`) enter the application here: they call services and never reach past them to the persistence layer, and `pyproject.toml` `[tool.importlinter]` owns what each may import (`docs/ARCHITECTURE.md` §5 is the prose owner).
- The rules every service applies — the scope every read and write carries, the tables that take no UPDATE, what is never written to a log — are `AGENTS.md`'s ("Non-negotiable contracts"); this layer is where they are applied: a service passes the caller's `user_id` down and writes only through repositories.
- Plugin code runs only in the worker through `backend/app/services/plugin_fetch.py` / `backend/app/services/plugins.py` and `backend/app/fetch/`; see `docs/plugins.md`.
- A curated compose failure is never a legacy edition: the engines store different page models and there is no fallback (`backend/app/services/curated_compose.py`).

## Call/data flow
- `backend/app/worker.py` -> `scheduler.schedule_due` (once per tick) enqueues `ingest` at `slot - lead` and `compose` at the slot; missed slots collapse to one catchup, no backfill. `jobs.py` executes them.
- Compose: pool read -> engine -> `edition_writer.py` writes rows/stores the frozen plan through repositories. Reader/API services read frozen editions.
- `docs/user-flows.md` owns the onboarding/job sequence it governs; `docs/auth-and-api.md` owns auth endpoints.

## Tests and commands
- `uv run lint-imports` — the entry-point and repository contracts.
- `uv run pytest backend/tests/test_scheduler_db.py backend/tests/test_job_queue.py -q` — DB tests are `slow`; run the Postgres-at-head form in `backend/AGENTS.md`.
- `uv run pytest backend/tests/test_curated_compose_db.py -q`

## Known risks or uncertainty
- 76 modules mix job orchestration with per-surface services; splitting `backend/app/services/` by domain is deferred until the land queue drains.
- Scoping bugs are 404-vs-403 tests, not type errors; prove scoping and immutability with tests, not by reading the code (`backend/AGENTS.md`).
