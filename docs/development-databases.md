# Development databases

`setup.py` chooses two databases independently: where the app connects and where the disposable test suite connects.

## App database

- **Local container (default):** `--db local` fetches `postgres:17`, starts it and writes matching `POSTGRES_*` values to `.env`; `compose.yaml` reads the same values.
- **Remote Postgres:** `--db cloud --database-url postgresql://...` provisions nothing. Add `--direct-database-url` when the URL is a transaction-mode pooler: migrations take an advisory lock a pooler cannot hold.

Change `DATABASE_URL` and `DATABASE_DIRECT_URL` together; they must name the same database, and a mismatch sends migrations to a different database than the app reads. `TEST_DATABASE_URL` never aliases the app database in development or production; loopback aliases (`127.0.0.1`, `localhost`) name the same target.

## Test database

The `slow` suite covers repositories, auth, sessions, migrations and the last-admin guardrail. It runs only against a disposable Postgres at Alembic head. SQLite cannot prove the queue, row locks, `RESTRICT` rules, retention, advisory locks or schedules.

- `--test-db docker` (default with a local app database): creates, resets and migrates `<db>_test`.
- `--test-db skip`: leaves `TEST_DATABASE_URL` unset; the slow suite skips.
- `--test-db url --test-db-url postgresql://...`: migrates that database and never drops it.

The last-admin tests assert a **global** count of enabled admins and skip when one exists. Point the suite at a database with an admin and that check silently disappears.

Scheduler database tests share the database fixture: each test in `backend/tests/test_scheduler_db.py` parks due profiles and restores them with a compare-and-set. xdist workers each provision their own database, so the suite runs under `-n`.

## Backup, restore and reset

Back up Postgres, the `avatar-data` volume, the notebook directory and `.env` separately; database backups exclude avatars. Keep `SECRETS_KEY` with its matching database backup: losing it makes stored source secrets unrecoverable. Derived pictures are a disposable cache. Operator steps live in [self-host and operators](../README.md#self-host-with-docker).

Destructive reset runs only against a positively identified local development database, never an implicit remote, shared, test or production target; `scripts/reset_dev_db.py` shares `backend/app/db_targets.py::validate_reset_target` and `preflight_reset_target`, and `--apply` requires a verified backup manifest from `scripts/db_backup.py backup` (manifest shape, dump checksum, matching `SECRETS_KEY`, code SHA, archive listing and target database) plus database owner, non-empty database and no other client sessions before dropping anything. Migrations run explicitly as a one-shot `compose --profile migrate` step or `scripts/migrate.py`, never on API/worker start; `/readyz` checks the migration head and gates the app profile. Production requires matching `DATABASE_URL` and direct/session-mode `DATABASE_DIRECT_URL`.

Local Postgres backup and restore are explicit operator commands in `scripts/db_backup.py`:

```sh
uv run python scripts/db_backup.py backup
uv run python scripts/db_backup.py verify --manifest <path>
uv run python scripts/db_backup.py restore --manifest <path> --scratch-database <tdt_restore_name>
uv run python scripts/db_backup.py check-reset --confirm-database <name>
uv run python scripts/reset_dev_db.py --confirm-database <name>
uv run python scripts/reset_dev_db.py --apply --confirm-database <name> --backup-manifest <path>
```

`backup_database` writes a private local `pg_dump -Fc` dump and JSON manifest (code SHA, dump SHA-256, table count, expiry, password-free identity, one-way `SECRETS_KEY` fingerprint). `verify_backup` checks manifest shape, size, checksum, key, code SHA and archive listing; `restore_drill` accepts only a local `tdt_restore_*` scratch database, verifies the key before `pg_restore`, and checks table count and restored source-secret decryption. Tool output is suppressed: no secrets or item content are logged. Settings are `DB_BACKUP_ENABLED` (default true), `DB_BACKUP_DIR` (default `data/backups`; a local path, never a URL), `DB_BACKUP_RETENTION_DAYS` (default 14), `DB_BACKUP_PG_DUMP`, `DB_BACKUP_PG_RESTORE` and `DB_BACKUP_VERIFY_AFTER_DUMP`. Nothing uploads; there is no scheduled or automatic backup or pruning, and the dump covers Postgres only. Retention is recorded as manifest `expires_at`; verify and restore do not refuse an expired manifest.

`backend/app/db_targets.py::classify_target` separates development, test, production, shared, empty and ambiguous targets; `validate_reset_target` and `preflight_reset_target` guard destructive dev reset (exact confirmation, verified backup manifest required, owner/non-empty/no other sessions). `scripts/reset_dev_db.py` uses those shared guards before dropping and recreating the confirmed database. Production is never implicitly migrated or reset.

## Workers and shared databases

One worker per database. `FOR UPDATE SKIP LOCKED` stops two workers claiming the same job, not worker A claiming worker B's job on a shared database.

The worker refuses to start unless `RUN_WORKER=1` is set. `compose.yaml` sets it on the `worker` service; set it in the unit file when self-hosting without Compose. The guard prevents an accidental worker start, not another worker on the same database.

## Switch databases

Re-run setup with different flags; it rewrites the URLs in `.env`. Restart the API afterwards.

```bash
uv run python scripts/setup.py --db cloud --database-url postgresql://... --test-db docker
uv run python scripts/setup.py --db local
```

Next: [Run the app](development-setup.md) · [Self-host and operators](../README.md#self-host-with-docker) · [Migrations](migrations.md)
