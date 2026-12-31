---
governs: backend/app/db_targets.py backend/tests/db_urls.py scripts/db_backup.py scripts/reset_dev_db.py scripts/setup.py
verified: 2026-12-31
---

# Development databases

`scripts/setup.py` configures the **app database** and the **disposable test database** independently.

## App database

| Flag | Behavior |
|---|---|
| `--db local` *(default)* | Fetches `postgres:17`, starts it, and writes matching `POSTGRES_*` values to `.env`; `compose.yaml` reads the same values |
| `--db cloud --database-url postgresql://...` | Provisions nothing; uses remote Postgres. Add `--direct-database-url` when the URL is a transaction-mode pooler (migrations take an advisory lock a pooler cannot hold) |

- Change `DATABASE_URL` and `DATABASE_DIRECT_URL` together; they must name the same database, and a mismatch sends migrations to a different database than the app reads.
- `TEST_DATABASE_URL` never aliases the app database in development or production; loopback aliases (`127.0.0.1`, `localhost`) name the same target.

## Test database

The `slow` suite covers repositories, auth, sessions, migrations and the last-admin guardrail. It runs only against a disposable **PostgreSQL** database at Alembic head; SQLite cannot prove the queue (`SKIP LOCKED`), row locks, `RESTRICT` rules, retention, advisory locks or schedules.

- **Single URL owner:** `backend/tests/db_urls.py` reads `TEST_DATABASE_URL` from the environment or `.env` only — never `DATABASE_URL` or an implicit localhost fallback — and renders it password-intact with `dsn(url)` (`render_as_string(hide_password=False)`). Never stringify a SQLAlchemy URL with `str(url)`: it masks the password as `***`, which trust-auth local Postgres accepts and SCRAM rejects; a static guard refuses that masked form in tests, scripts and harness tests.
- `--test-db docker` *(default with a local app database)*: creates, resets and migrates `<db>_test`.
- `--test-db skip`: an explicit choice. Setup removes `TEST_DATABASE_URL` from `.env` and its verification run, reports the skipped slow suite, and keeps the rest of the suite green; only `slow`-marked tests skip, and unmarked tests that reach the database fail honestly. Pure tests build `Settings` with a non-connecting URL (`DEAD_URL`), so they never ask for a test database.
- `--test-db url --test-db-url postgresql://...`: migrates that database and never drops it.
- **Last-admin guardrail:** Tests assert a **global** count of enabled admins and skip when one exists. Point the suite at a database with an admin and that check silently disappears.
- **xdist safety:** Each worker provisions its own database, so the suite runs under `-n`; scheduler database tests (`backend/tests/test_scheduler_db.py`) share the fixture, and each test parks due profiles and restores them with a compare-and-set.

## Backup, restore and reset

Back up Postgres, the `avatar-data` volume, the notebook directory and `.env` separately; database backups exclude avatars. Keep `SECRETS_KEY` separately from its matching database backup, never inside the backup directory: losing it makes stored source secrets unrecoverable. Keep the erasure tombstone log outside `DB_BACKUP_DIR` too: it is the durable revocation list any restore reconciles before serving. Derived pictures are a disposable cache. Operator steps live in [self-host and operators](../README.md#self-host-with-docker).

Destructive reset runs only against a positively identified local development database, never an implicit remote, shared, test or production target. `scripts/reset_dev_db.py` uses the shared `app.db_targets` guard, refuses ambiguous/non-local/non-development targets, and its `--apply` path requires a verified backup manifest from `scripts/db_backup.py backup` (manifest shape, dump checksum, assets, expiry, matching `SECRETS_KEY`, code SHA, archive listing and target database) plus preflight of the target (owner, non-empty, no other client sessions) before dropping anything. Migrations run explicitly as a one-shot `compose --profile migrate` step or `scripts/migrate.py`, never on API/worker start; `/readyz` checks the migration head and gates the app profile. Production requires matching `DATABASE_URL` and direct/session-mode `DATABASE_DIRECT_URL`.

Local Postgres backup and restore are explicit operator commands in `scripts/db_backup.py`:

```sh
uv run python scripts/db_backup.py backup
uv run python scripts/db_backup.py verify --manifest <path>
uv run python scripts/db_backup.py restore --manifest <path> --scratch-database <tdt_restore_name>
uv run python scripts/db_backup.py restore --manifest <path> --scratch-database <tdt_restore_name> --assets-to <empty-dir>
uv run python scripts/db_backup.py prune
uv run python scripts/db_backup.py check-reset --confirm-database <name>
uv run python scripts/reset_dev_db.py --confirm-database <name>
uv run python scripts/reset_dev_db.py --apply --confirm-database <name> --backup-manifest <path>
```

| Detail | Behavior |
|---|---|
| `backup_database` | Writes a private local `pg_dump -Fc` dump, a `<stem>.assets/` snapshot of the pinned base fonts, licence texts and generated font CSS, and a JSON manifest (code SHA, dump SHA-256, asset path/SHA-256/bytes, table count, expiry, password-free identity, one-way `SECRETS_KEY` fingerprint). Never writes `SECRETS_KEY` or `.env`. |
| `verify_backup` | Checks manifest shape, timestamps, dump size/checksum, asset checksums, key fingerprint, code SHA and archive listing without touching a database, and refuses an expired manifest (`ExpiredBackup`) before any restore runs. |
| Erasure tombstones | Account erase records durable tombstones in `DB_ERASURE_TOMBSTONE_FILE` outside `DB_BACKUP_DIR`. `backup_database` refuses a new dump while tombstoned rows remain live (`ResidualErasedData`), and prunes expired valid bundles after a successful backup; `prune` does the same on demand. |
| `restore_drill` | Accepts only a local `tdt_restore_*` scratch database; verifies key and expiry before `pg_restore`, re-applies tombstoned account deletions before readback or serving, and refuses a restored database that still holds tombstoned rows. Copies the asset bundle into `--assets-to` when given (an empty target), and checks table count, restored source-secret decryption and an offline reopen of the newest owned edition: stored plan digest and wire bytes/ETags must match its `artifact_manifest` and the pinned font files in the restored bundle. Local drill only: records elapsed time and byte counts for that run, no RPO/RTO or durability promise. Tool output is suppressed: no secrets or item content are logged. |
| Config env vars | `DB_BACKUP_ENABLED` (default true), `DB_BACKUP_DIR` (default `data/backups`; a local path, never a URL), `DB_BACKUP_RETENTION_DAYS` (default 30), `DB_ERASURE_TOMBSTONE_FILE` (default `data/erasure-tombstones.jsonl`), `DB_BACKUP_PG_DUMP`, `DB_BACKUP_PG_RESTORE`, `DB_BACKUP_VERIFY_AFTER_DUMP`. Nothing uploads; there is no scheduled or automatic backup, and the dump covers Postgres plus the pinned font/licence/CSS bytes only (avatars, notebook files, `.env`, CAS and remote pictures are separate). |
| Reset guard | `backend/app/db_targets.py::classify_target` separates development, test, production, shared, empty and ambiguous targets; `validate_reset_target` and `preflight_reset_target` are the only reset target/preflight guard (exact confirmation, verified backup manifest required, owner/non-empty/no other sessions). Production is never implicitly migrated or reset. `scripts/reset_dev_db.py` calls that shared guard for both its plan and `--apply` paths; there is no second target classifier. |
| Migrations | Explicit one-shot `compose --profile migrate` step or `scripts/migrate.py` — never on API/worker start. `/readyz` checks the migration head and gates the app profile. |

## Workers and shared databases

- **One worker per database:** `FOR UPDATE SKIP LOCKED` prevents two workers claiming the same job, not worker A claiming worker B's job on a shared database.
- **`RUN_WORKER=1` guard:** The worker refuses to start unless `RUN_WORKER=1` is set. `compose.yaml` sets it on the `worker` service; set it in the unit file when self-hosting without Compose. It prevents an accidental worker start, not another worker on the same database.

## Switch databases

Re-run setup with different flags; it rewrites the URLs in `.env`. Restart the API afterwards:

```bash
uv run python scripts/setup.py --db cloud --database-url postgresql://... --test-db docker
uv run python scripts/setup.py --db local
```

Next: [Run the app](development-setup.md) · [Self-host and operators](../README.md#self-host-with-docker) · [Migrations](migrations.md)
