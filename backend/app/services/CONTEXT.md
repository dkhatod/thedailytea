# Subsystem: services — orchestration and the persistence boundary

Last verified against: 1d0bc215d (2026-12-23)
Relevant code: `backend/app/services/` · `backend/app/worker.py` · `backend/app/services/curated_compose.py`

## Key contract/invariants
- Entry points (`backend/app/api/`, `backend/app/worker.py`) enter here; `pyproject.toml` `[tool.importlinter]` owns what each may import (`docs/ARCHITECTURE.md` §5 owns the prose).
- The rules every service applies are `AGENTS.md`'s ("Non-negotiable contracts"); a service passes the caller's scope down and writes only through `backend/app/repositories/`.
- Plugin code runs in the worker (`backend/app/services/plugins.py`, `docs/plugins.md`); a curated compose failure is never a legacy edition (`backend/app/services/curated_compose.py`).

## Call/data flow
- `backend/app/worker.py` -> `scheduler.schedule_due` enqueues `ingest` and `compose`; missed slots collapse to one catchup; `jobs.py` executes them.
- Compose: pool read -> engine -> `edition_writer.py` stores rows through repositories. `docs/user-flows.md` owns the sequence; `docs/auth-and-api.md` owns auth.

## Tests and commands
- `uv run lint-imports`
- `uv run pytest backend/tests/test_scheduler_db.py backend/tests/test_job_queue.py -q`
- `uv run pytest backend/tests/test_curated_compose_db.py -q`

## Known risks or uncertainty
- Flat service modules group by domain prefix; `pyproject.toml` `[tool.importlinter]` owns the import boundaries.
- Foreign-resource scoping and immutability are proved by tests, not reading code (`AGENTS.md`, `backend/AGENTS.md`).
