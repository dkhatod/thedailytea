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

Migrations use `DATABASE_DIRECT_URL` (default `DATABASE_URL`) and take a session advisory lock, so use a direct or session-mode connection, never a transaction-mode pooler (see [deployment](../README.md#self-host-with-docker), [development databases](development-databases.md)). The app profile never starts `migrate`; `/readyz` checks database plus migration head and web/worker wait for it. Cloud/remote databases are probed, never migrated implicitly. A local development database can be wiped and rebuilt through `scripts/reset_dev_db.py`; it refuses non-development, test, production, non-local or unconfirmed targets and requires a verified backup manifest before `--apply`.
3. Regenerate the catalog against a database migrated to head:

```bash
uv run python scripts/gen_schema_doc.py --check
```

Require `up to date`; an unreachable database skips the comparison and exit zero alone is not proof. Then regenerate §3 with `make schema-doc` (or bare `uv run python scripts/gen_schema_doc.py`) and commit the generated block. Relevant tests: `backend/tests/test_migration_graph.py` and the schema/model drift tests.
