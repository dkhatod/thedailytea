# Development setup

Set up Postgres, dependencies and `.env`, then run the API, web app and worker locally.

## Setup

```bash
python3 scripts/fetch_core_models.py
make setup
```

`make setup` installs missing tooling, asks where the app and test suite connect, writes `.env` and verifies the install. It is safe to re-run; `make setup-check` reports missing Python/frontend dependencies and `.env` with the exact fix command, exits 1 when anything is missing, and changes nothing. For the default native stealth capability add `uv sync --all-groups --extra stealth` and `uv run python -m playwright install chromium`; the default Docker image already installs both (`INSTALL_STEALTH=1`), and `INSTALL_STEALTH=0` builds the lean opt-out.

For a non-interactive run, pass the answers as flags:

```bash
uv run python scripts/setup.py --db local --test-db docker
```

For a cloud app database with no Docker at all, choose `--test-db skip` explicitly:

```bash
uv run python scripts/setup.py --db cloud --database-url postgresql://... --test-db skip
```

`--test-db skip` leaves `TEST_DATABASE_URL` unset for verification (even when the shell exports one), reports that the slow suite was skipped, and requires the rest of the suite to pass. Choose `--test-db url` with a migrated disposable database, or `--test-db docker`, to run the slow suite locally.

See [database choices](development-databases.md) for flags and caveats, or skip `setup.py` with [manual setup](#manual-setup).

## Manual setup

```bash
python3 scripts/fetch_core_models.py
uv python install
uv sync --all-groups --extra stealth
uv run python -m playwright install chromium
cd frontend && npm ci && cd ..
cp .env.example .env
docker compose up -d postgres
```

Stealth browser rendering is installed by default in the Docker image (`INSTALL_STEALTH=1`) and natively with the `--extra stealth` dependency extra plus Chromium above. For a lean native environment without stealth fetchers, omit `--extra stealth` and the Playwright install; for a lean image use `INSTALL_STEALTH=0 docker compose --profile app up -d --build`. Every account still defaults to stealth and can opt out through `PUT /v1/me/fetch-policy {"mode":"safe"}`.

Set `SECRETS_KEY` in `.env` to a generated secret:

```bash
python3 -c 'import secrets; print(secrets.token_urlsafe(48))'
```

For the slow suite, create a disposable test database, migrate it, and point `TEST_DATABASE_URL` at it (the environment or `.env`; tests never read `DATABASE_URL`):

```bash
docker compose exec postgres psql -U dailytea -d postgres \
  -c 'CREATE DATABASE dailytea_test OWNER dailytea;'
DATABASE_URL=postgresql://dailytea:dailytea@127.0.0.1:5432/dailytea_test \
DATABASE_DIRECT_URL=postgresql://dailytea:dailytea@127.0.0.1:5432/dailytea_test \
  uv run python scripts/migrate.py
TEST_DATABASE_URL=postgresql://dailytea:dailytea@127.0.0.1:5432/dailytea_test \
  uv run pytest -m slow
```

Without a test database (`--test-db skip` or `TEST_DATABASE_URL` unset), only `slow`-marked tests skip; `uv run pytest` must stay green.

## Environment

`ENVIRONMENT` names `development`, `test` or `production` explicitly and is required whenever `ALLOWED_ORIGINS` is configured. Production refuses a placeholder `SECRETS_KEY` and requires `ALLOWED_ORIGINS`; unknown `TDT_*` names in the environment or `.env` are refused. `.env.example` is bootable and checked by `uv run python scripts/config_explain.py --check-env-example`. Telemetry is on by default in development and test and off in production; `TDT_LOCAL_TELEMETRY` opts in locally, and frontend and Compose read shared `TDT_*` names from `.env`; retired `TDT_` names are refused.

## Run

Start each in its own terminal:

```bash
make dev-api
make dev-web
make dev-worker
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). The worker processes source refreshes and edition jobs; without it onboarding stays queued.

The API and worker never migrate on start. Apply migrations explicitly once per database; for Compose run the migration step before the app profile:

```bash
docker compose --profile migrate run --rm migrate
docker compose --profile app up -d
```

The app profile never starts `migrate`; its API health check is `/readyz` (database plus migration head), and web and worker wait for it, so starting without migrations fails closed. Cloud/remote databases are probed but never migrated implicitly; run `scripts/migrate.py` with the intended URL explicitly. A local development database can be wiped and rebuilt through `scripts/reset_dev_db.py`; it refuses non-development, test, production, non-local or unconfirmed targets and requires a manifest-verified backup before `--apply`.

For local E2E tests, install Playwright browsers:

```bash
make setup-browsers
```

Check a change with [tooling](tooling.md); operator duties are in the [self-host section](../README.md#self-host-with-docker).
