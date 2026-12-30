# The Daily Tea

The Daily Tea turns sources you choose into a newspaper you can read from
beginning to end. It collects feeds and other sources, then composes them into
editions on your schedule. There is no infinite scroll.

See [Product](docs/product.md) for what is built and its boundaries, and [Start by task](docs/README.md#start-by-task) to find current contracts and implementation details.

## Self-host with Docker

You need Git, Docker with Compose, and Python 3 to generate the instance's
secrets. The first build downloads dependencies and may take several minutes.

```bash
git clone https://github.com/dkhatod/thedailytea.git
cd thedailytea
```

Create a private `.env` from the Docker example. This command refuses to replace
an existing `.env`:

```bash
python3 - <<'PYSETUP'
from pathlib import Path
import secrets

config = Path('.env.docker.example').read_text()
config = config.replace('CHANGE_ME_POSTGRES_PASSWORD', secrets.token_hex(32))
config = config.replace('CHANGE_ME_SECRETS_KEY', secrets.token_urlsafe(48))
with Path('.env').open('x') as f:
    f.write(config)
PYSETUP
```

Apply migrations explicitly, then start the app profile:

```bash
docker compose --profile migrate run --rm --build migrate
docker compose --profile app up -d --build
```

The app profile never starts `migrate`; its API readiness check waits for the
migrated schema before web and worker start.

On Linux, the notebook directory must be writable by container user 10001.
Create `harness-local/vault` and give that user access before starting if you
want to use the notebook.

Open [http://127.0.0.1:3000](http://127.0.0.1:3000), sign up, choose sources and create your first
paper. The worker fetches the sources and builds the edition, so the first one
can take a few minutes. Docker restarts the app and database after a reboot
unless you stopped them yourself. Make sure Docker starts when your machine
boots. To check the services or follow their logs:

```bash
docker compose --profile app ps
docker compose --profile app logs -f
```

Use `127.0.0.1`, not `localhost`, in your browser. Spotify requires a loopback
IP for local redirects, and cookies do not carry between the two hostnames.
See the [Spotify setup guide](docs/connect-spotify.md).

### Operations, backups and public access

To update, back up your data, pull the new code and rebuild:

```bash
git pull
docker compose --profile migrate run --rm --build migrate
docker compose --profile app up -d --build
```

The `app` profile starts bundled Postgres, the API, the worker and web; migrations are an explicit `--profile migrate` step and `/readyz` gates boot. It starts bundled Postgres even when `DATABASE_URL` names a remote server. Only web is publicly intended; Compose also binds API (`8000`) and Postgres (`5432`) to `127.0.0.1` for local debugging. Never publish the internal FastAPI API through the public proxy. TLS, DNS and the reverse proxy are operator-owned; bring web and the proxy onto the same host or network.

Stealth browser rendering is on by default: the image builds with `INSTALL_STEALTH=1` (Scrapling fetcher extra plus Chromium), and stealth fetch is the default account policy. Accounts opt out to safe fetch with `PUT /v1/me/fetch-policy {"mode":"safe"}`, restoring robots.txt and rate limits and disabling stealth render and Cloudflare solving. For native development run `uv sync --extra stealth && uv run python -m playwright install chromium`; for a lean image without the browser stack build with `INSTALL_STEALTH=0 docker compose --profile app up -d --build`. Cloudflare challenge solving is attempted on stealth render paths, disabled under the safe opt-out, and never bypasses auth, paywall or login.

Before public access, set `PUBLIC_ORIGIN`, `PUBLIC_BASE_URL` and `ALLOWED_ORIGINS` to the exact HTTPS origin. `ALLOWED_ORIGINS` unset outside development fails closed (403) on state-changing requests; `ENVIRONMENT=production` also makes the session cookie `Secure`, and rejects identical `DATABASE_URL` and `DATABASE_DIRECT_URL` strings even when both name the same database. Use a direct or session-mode connection for `DATABASE_DIRECT_URL` (migrations serialize with a session advisory lock, which a transaction-mode pooler cannot hold); API, worker and the `python -m app.ops` CLI use `DATABASE_URL` with prepared statements disabled. `SIGNUP_MODE` is only a first-start default: a stored `instance_settings.signup_mode` row wins, and changing the env later does not close signup. `TDT_API_HOST` declares the API bind host (a host or IP address). In production `ALLOWED_ORIGINS` must name at least one origin, `SECRETS_KEY` must be at least 32 bytes and not a template placeholder, and local telemetry is off by default (`TDT_LOCAL_TELEMETRY` opts in). Let the proxy pass 3 MiB request bodies for avatar uploads; match Compose's Postgres 17 with UTF-8 and locale `C` in production.

Source credits are on by default in the reader, colophon and footers. `CREDIT_DISPLAY=show` and `CREDIT_PLACEMENT=all` are the compliant defaults; hiding credits is only for private/personal self-hosted use and requires `CREDIT_DISPLAY=hide` with `CREDIT_OPTOUT_ACKNOWLEDGED=true` (an unacknowledged hide fails startup), where the operator assumes responsibility for the source's terms. Details: [reader credits](docs/reader.md#credits-and-attribution).

Back up Postgres, the `avatar-data` volume, the notebook directory (`harness-local/vault` by default) and `.env` separately; database backups exclude avatars. Keep `SECRETS_KEY` separate from the backup bundle and restore it with its matching database: losing it makes stored source secrets unrecoverable; changing it without re-encrypting makes them unreadable. Local `scripts/db_backup.py` bundles a `pg_dump`, pinned base fonts/licences/CSS and a SHA-256 manifest, refuses and rotates expired bundles on the 30-day default window, records account erase tombstones outside backups and re-applies them on restore, verifies the bundle, and drills a restore plus offline reopen into a disposable `tdt_restore_*` database; see [development databases](docs/development-databases.md#backup-restore-and-reset). Every API and worker process sharing a database must use the same key (at least 32 bytes). Derived pictures are a disposable cache. Compose mounts `avatar-data` at `/var/lib/dailytea/avatars` (`AVATARS_DIR`; native development defaults to `data/avatars`); keep it writable by the API user, off the proxy and shared across API replicas, since removing the named volume deletes it. Set `BODY_SIZE_LIMIT=3M` on web outside Compose; upload limits and avatar formats are in [auth and API](docs/auth-and-api.md).

API and worker write JSON logs to a stream (Python's default stderr) with a redaction filter for URLs, Bearer tokens and credential-shaped pairs. There is no retention, shipping, alerting or dashboard layer; connect process output to your own logging system. Item content is never logged; unexpected failures record a safe exception type and stack locations only (no messages, source lines, locals, SQL parameters or content), and failures return stable reader-safe error codes. `/healthz` is liveness and `/readyz` checks a database round trip and the Alembic head (both unauthenticated on the internal API). The worker has no HTTP health check; it writes a `worker_heartbeat` row every 15 seconds and counts alive within 60 seconds. `GET /v1/jobs/{job_id}` and `GET /v1/jobs/failures` are caller-scoped reader-safe views, not an operator dashboard; diagnose from worker logs by job ID and the `jobs` row ([data model](docs/data-model.md)).

## Develop

From the repository root:

```bash
python3 scripts/fetch_core_models.py  # picture models, verified by SHA-256
make setup
```

Without Docker, `make setup ARGS="--db cloud --database-url postgresql://... --test-db skip"` uses a remote app database and skips only the slow test suite.

Start `make dev-api`, `make dev-web` and `make dev-worker` in separate terminals.
Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Without the worker, source refreshes and first editions stay queued.

See [development setup](docs/development-setup.md) (including manual setup), [database options](docs/development-databases.md) and [tooling](docs/tooling.md), then [contributor rules](AGENTS.md) before making changes.


## Documentation

Start at [docs/README.md](docs/README.md#start-by-task) for any task. Common owners: [Connect Spotify](docs/connect-spotify.md), [tooling and checks](docs/tooling.md), [product](docs/product.md).

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) to contribute and [SECURITY.md](SECURITY.md)
to report a vulnerability privately.

## License

The Daily Tea is available under the [GNU AGPL-3.0-or-later](LICENSE). Third-party
models, fonts and other assets retain their own licenses; see the
[third-party asset inventory](docs/third-party-assets.md).
