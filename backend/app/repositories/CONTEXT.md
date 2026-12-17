# Subsystem: repositories — the only code that touches SQL, scoped per user

Last verified against: 90565a148 (2026-12-17)
Relevant code: `backend/app/repositories/base.py` · `backend/app/repositories/editions.py` · `backend/app/repositories/edition_writes.py` · `backend/app/repositories/item_versions.py` · `backend/app/repositories/read_state.py` · `backend/app/repositories/sources.py` · `backend/app/repositories/profiles.py` · `backend/app/repositories/users.py`

## Key contract/invariants
- `backend/app/repositories/base.py::BaseRepository` is the scoping contract: construction requires `user_id`, so there is no unscoped query state to reach. Every query filters by `self.user_id`; a foreign row is not found (404), never 403.
- `editions` and `item_versions` are append-only. Never issue an UPDATE against either.
- SQLAlchemy Core expressions are the default; raw `text()` is reserved for what Core cannot express (`FOR UPDATE`, `DISTINCT ON`) and documented in `docs/ARCHITECTURE.md` §5. `backend/app/models/` mirrors `docs/schema.md` as plain table definitions, no ORM.
- `docs/data-model.md` carries `governs:` over this directory and `backend/migrations/versions/`; `docs/schema.md` is generated. `harness/harness.toml` owns the seam check for `backend/app/repositories/` — do not restate it here.

## Call/data flow
- A service constructs a repository with an `AsyncSession` and the caller's `user_id`, calls its read/write method, and maps a missing row to 404. Repositories never call services, APIs or features; they do not import `app.api` (import-linter in `pyproject.toml`).
- Migrations in `backend/migrations/versions/` own the schema; a schema change is `gated` in `harness/harness.toml` and needs an ADR when it changes a decision.

## Tests and commands
- `uv run lint-imports`
- `uv run pytest backend/tests/test_repositories.py::test_a_repository_cannot_be_built_without_a_user_id -q --durations=10` — the seam check's command.
- `uv run pytest backend/tests/test_repositories.py -q` (DB tests need Postgres at Alembic head; see `backend/AGENTS.md`).
- `make schema-doc` after a migration changes the schema.

## Known risks or uncertainty
- `docs/schema.md` and the migration digest are generated; do not hand-edit them.
- A repository module per aggregate is the convention, but read/write splits are uneven; check the aggregate's existing module before adding a method.
