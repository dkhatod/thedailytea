# Development databases

`setup.py` chooses two databases independently: where the app connects and where the disposable test suite connects.

## App database

- **Local container (default):** `--db local` fetches `postgres:17`, starts it and writes matching `POSTGRES_*` values to `.env`; `compose.yaml` reads the same values.
- **Remote Postgres:** `--db cloud --database-url postgresql://...` provisions nothing. Add `--direct-database-url` when the URL is a transaction-mode pooler: migrations take an advisory lock a pooler cannot hold.

Change `DATABASE_URL` and `DATABASE_DIRECT_URL` together; a mismatch sends migrations to a different database than the app reads.

## Test database

The `slow` suite covers repositories, auth, sessions, migrations and the last-admin guardrail. It runs only against a disposable Postgres at Alembic head. SQLite cannot prove the queue, row locks, `RESTRICT` rules, retention, advisory locks or schedules.

- `--test-db docker` (default with a local app database): creates, resets and migrates `<db>_test`.
- `--test-db skip`: leaves `TEST_DATABASE_URL` unset; the slow suite skips.
- `--test-db url --test-db-url postgresql://...`: migrates that database and never drops it.

The last-admin tests assert a **global** count of enabled admins and skip when one exists. Point the suite at a database with an admin and that check silently disappears.

Scheduler database tests share the database fixture: each test in `backend/tests/test_scheduler_db.py` parks due profiles and restores them with a compare-and-set. xdist workers each provision their own database, so the suite runs under `-n`.

## Backup, restore and reset

Back up Postgres, the `avatar-data` volume, the notebook directory and `.env` separately; database backups exclude avatars. Keep `SECRETS_KEY` with its matching database backup: losing it makes stored source secrets unrecoverable. Derived pictures are a disposable cache. Operator steps live in [self-host and operators](../README.md#self-host-with-docker).

Destructive reset runs only against a positively identified local development database, never an implicit remote, shared, test or production target; `scripts/reset_dev_db.py` refuses ambiguous/non-local/non-development targets and requires a non-empty backup file before `--apply`. Migrations run explicitly as a one-shot `compose --profile migrate` step or `scripts/migrate.py`, never on API/worker start; `/readyz` checks the migration head and gates the app profile. Production requires matching `DATABASE_URL` and direct/session-mode `DATABASE_DIRECT_URL`.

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
