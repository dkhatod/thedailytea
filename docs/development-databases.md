---
governs: backend/app/db_targets.py backend/tests/db_urls.py scripts/db_backup.py scripts/reset_dev_db.py scripts/setup.py
verified: 2026-12-31
---

# Development databases

`scripts/setup.py` configures the **app database** and the **disposable test database** independently.

## App database

| Flag | Behavior |
|---|---|
| `--db local` *(default)* | Fetches `postgres:17`, starts it, and writes matching `POSTGRES_*` values to `.env` |
| `--db cloud --database-url postgresql://...` | Uses remote Postgres without provisioning; add `--direct-database-url` if the main URL uses a transaction-mode pooler (migrations require a session-level advisory lock) |

- Always update `DATABASE_URL` and `DATABASE_DIRECT_URL` together so migrations and app queries target the same database.
- `TEST_DATABASE_URL` may never alias the app database (`127.0.0.1` and `localhost` count as the same host).

## Test database

The `slow` suite covers repositories, auth, sessions, migrations, and the last-admin guardrail. It runs only against a disposable **PostgreSQL** database at Alembic head (SQLite cannot prove `SKIP LOCKED`, row locks, `RESTRICT`, retention, advisory locks, or schedules).

- **Single URL owner:** `backend/tests/db_urls.py` reads `TEST_DATABASE_URL` from the environment or `.env` only — never `DATABASE_URL` or an implicit localhost fallback — and formats it with `render_as_string(hide_password=False)`. Never call `str(url)` (masks passwords as `***`, which SCRAM rejects).
- `--test-db docker` *(default)*: creates, resets, and migrates `<db>_test`.
- `--test-db skip`: removes `TEST_DATABASE_URL` from `.env`; `slow` tests skip explicitly, unmarked DB tests fail honestly, and pure tests use `DEAD_URL`.
- `--test-db url --test-db-url postgresql://...`: migrates the database and never drops it.
- **Last-admin guardrail:** Skips silently if any enabled admin already exists in the target DB — always use a disposable DB.
- **xdist safety:** Each worker provisions its own DB; scheduler tests park and restore due profiles with compare-and-set.

## Backup, restore and reset

Back up Postgres, the `avatar-data` volume, the notebook directory, and `.env` separately. Store `SECRETS_KEY` separately from the dump (losing it makes encrypted source secrets unrecoverable). Derived pictures are disposable cache.

```sh
uv run python scripts/db_backup.py backup
uv run python scripts/db_backup.py verify --manifest <path>
uv run python scripts/db_backup.py restore --manifest <path> --scratch-database <tdt_restore_name> [--assets-to <empty-dir>]
uv run python scripts/db_backup.py check-reset --confirm-database <name>
```

| Detail | Behavior |
|---|---|
| `backup_database` | Writes private `pg_dump -Fc`, `<stem>.assets/` (pinned base fonts, licenses, font CSS), and JSON manifest (SHA-256 checksums, `SECRETS_KEY` fingerprint, table count, expiry). Never writes `SECRETS_KEY` or `.env`. |
| `verify_backup` | Checks manifest shape, checksums, key fingerprint, code SHA, and archive listing without touching a DB. |
| `restore_drill` | Restores only into a local `tdt_restore_*` scratch DB; checks table count, secret decryption, and offline reopen of the newest owned edition. Local drill only — no RPO/RTO promise. |
| Config env vars | `DB_BACKUP_ENABLED` (`true`), `DB_BACKUP_DIR` (`data/backups`), `DB_BACKUP_RETENTION_DAYS` (`14`), `DB_BACKUP_PG_DUMP`, `DB_BACKUP_PG_RESTORE`, `DB_BACKUP_VERIFY_AFTER_DUMP`. No automatic upload or pruning. |
| Reset guard | `backend/app/db_targets.py::classify_target`, `validate_reset_target`, and `preflight_reset_target` refuse non-local, shared, ambiguous, or production targets and require a non-empty backup file before `scripts/reset_dev_db.py --apply`. |
| Migrations | Explicit one-shot `compose --profile migrate` or `scripts/migrate.py` — never on API/worker startup. `/readyz` checks migration head. |

## Workers and shared databases

- **One worker per database:** `FOR UPDATE SKIP LOCKED` prevents double-claiming the same job, not cross-worker contention on a shared DB.
- **`RUN_WORKER=1` guard:** The worker refuses to start unless `RUN_WORKER=1` is set (`compose.yaml` sets it for the `worker` service).

## Switch databases

Re-run setup with new flags to rewrite `.env`, then restart the API:

```bash
uv run python scripts/setup.py --db cloud --database-url postgresql://... --test-db docker
uv run python scripts/setup.py --db local
```

Next: [Run the app](development-setup.md) · [Self-host and operators](../README.md#self-host-with-docker) · [Migrations](migrations.md)
