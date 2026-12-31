# Migrations

The schema is PostgreSQL-only. The single hand-reviewed baseline migration `backend/migrations/versions/0001_baseline.py` owns DDL and triggers; the Core metadata catalog in `backend/app/models/` is the runtime model, and drift tests compare both with the live catalog. The generated catalog in [schema](schema.md) §3 is a snapshot, never executable DDL. Invariants, retention and erase order live in [data model](data-model.md).

## Add and apply a migration

1. Read the task contract and [data model](data-model.md); a schema or scoping change needs review. Change the hand-reviewed baseline migration and the Core metadata catalog in `backend/app/models/` together when a slice requires it. The immutability contract in [AGENTS.md](../AGENTS.md) covers `editions` and `item_versions`; new tables that reference `item_versions` register in `backend/app/core/retention.py` `RETENTION_REGISTRY`.
2. Apply migrations once per database with:

```bash
uv run python scripts/migrate.py
```

For Compose, run the explicit migration profile before the app profile:

```bash
docker compose --profile migrate run --rm migrate
docker compose --profile app up -d
```

Migrations use `DATABASE_DIRECT_URL` (default `DATABASE_URL`) and take a session advisory lock, so use a direct or session-mode connection, never a transaction-mode pooler (see [deployment](../README.md#self-host-with-docker), [development databases](development-databases.md)). The app profile never starts `migrate`; `/readyz` checks database plus migration head and web/worker wait for it. Cloud/remote databases are probed, never migrated implicitly. A local development database can be wiped and rebuilt through `scripts/reset_dev_db.py`; it refuses non-development, test, production, non-local or unconfirmed targets and requires a manifest-verified backup before `--apply`.
3. Regenerate the catalog against a database migrated to head:

```bash
uv run python scripts/gen_schema_doc.py --check
uv run python scripts/gen_schema_doc.py --check --fresh-db
```

The check is fail-closed: it requires `up to date`; an unreachable database or a database not at this tree's Alembic head exits 2 NOT MEASURED (never a skipped pass), and stale docs exit 1. `--fresh-db` creates a disposable database on the configured server, migrates it from this tree's migrations, compares and drops it, so the answer is about this tree rather than whichever migration a shared dev database last ran. Then regenerate §3 with `make schema-doc` (or `uv run python scripts/gen_schema_doc.py --fresh-db`) and commit the generated block. Source PRs never commit the generated block; source-mode `backend/tests/test_schema_doc_gate.py` asserts the stale/unmigrated refusals and records `DEFERRED/UNKNOWN` for exact integrated freshness, while integration/wave and the land train tip keep the exact exit-0 freshness assertion and run the same DB-backed `rederive` gate, failing closed when no database/migration is measurable. Relevant tests: `backend/tests/test_schema_doc_gate.py`, `backend/tests/test_migration_graph.py` and the schema/model drift tests.
