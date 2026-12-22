# Migrations

The schema is PostgreSQL-only and migrations define it; the generated catalog in [schema](schema.md) §3 is a snapshot, never executable DDL. Invariants and retention live in [data model](data-model.md).

## Add and apply a migration

1. Read the task contract and [data model](data-model.md); a schema or scoping change needs review. Follow the migration graph test and repository scoping rules.
2. Add one Alembic revision under `backend/migrations/versions/` with a single head. Never edit an existing revision. The immutability contract in [AGENTS.md](../AGENTS.md) covers `editions` and `item_versions`; new tables that reference `item_versions` register in `backend/app/core/retention.py` `RETENTION_REGISTRY`.
3. Apply migrations once per database with:

```bash
uv run python scripts/migrate.py
```

Migrations use `DATABASE_DIRECT_URL` (default `DATABASE_URL`) and take a session advisory lock, so use a direct or session-mode connection, never a transaction-mode pooler (see [deployment](../README.md#self-host-with-docker), [development databases](development-databases.md)). The API does not migrate on start.
4. Regenerate the catalog against a database at the intended revision:

```bash
uv run python scripts/gen_schema_doc.py --check
```

Require `up to date`; an unreachable database skips the comparison and exit zero alone is not proof. Then regenerate §3 with `make schema-doc` (or bare `uv run python scripts/gen_schema_doc.py`) and commit the generated block. The migration graph test is `backend/tests/test_migration_graph.py`; run it before integration.
