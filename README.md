# The Daily Tea

The Daily Tea turns sources you choose into a newspaper you can read from
beginning to end. It collects feeds and other sources, then composes them into
editions on your schedule. There is no infinite scroll.

[Product direction](docs/product-direction.md) describes design intent, not shipped capabilities. [Start by task](docs/README.md#start-by-task) to find current contracts and implementation details.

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

Open <http://127.0.0.1:3000>, sign up, choose sources and create your first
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

<details>
<summary>Updates, backups and public access</summary>

To update, back up your data, pull the new code and rebuild:

```bash
git pull
docker compose --profile migrate run --rm --build migrate
docker compose --profile app up -d --build
```

Back up the Postgres database, the `avatar-data` volume, the notebook directory
(`harness-local/vault` by default) and `.env` separately. Keep `SECRETS_KEY`
with its matching database backup: losing it makes stored source secrets
unreadable. The derived-picture volume is a disposable cache.

The default setup is for local use. Before public access, configure HTTPS, a
reverse proxy and restricted signup; set `PUBLIC_ORIGIN`, `PUBLIC_BASE_URL`
and `ALLOWED_ORIGINS` to the exact HTTPS origin. Review
[deployment and operator responsibilities](docs/testing-and-deployment.md#2-deployment).
The web port binds to loopback; put the reverse proxy on the same host or
configure an appropriate network before exposing it.

</details>

## Develop

From the repository root:

```bash
python3 scripts/fetch_core_models.py  # picture models, verified by SHA-256
make setup
```

Start `make dev-api`, `make dev-web` and `make dev-worker` in separate terminals.
Open <http://127.0.0.1:5173>. Without the worker, source refreshes and first editions stay queued.

See [development setup](docs/development-setup.md) for manual setup, database options and checks. Read [contributor rules](AGENTS.md) before making changes.

## Working on it

- `make help` — the four agent verbs, the full inventory command and the question router.
- `make explain ARGS=--map` — every target and the decision it changes; `docs/harness/README.md` routes a question to its page.
- `make verify-changed BASE=<ref>` — fast owner-tests gate over the tests and linters this change touches; `make land-check [BASE=<ref>]` is the full CI-parity pre-PR/pre-push floor.

## Documentation

- [Architecture and contracts](docs/README.md#start-by-task) — choose a task.
- [Spotify](docs/connect-spotify.md) — connect an account and configure redirects.
- [Testing and deployment](docs/testing-and-deployment.md) — checks, storage and operator responsibilities.
- [Product onboarding](docs/onboarding.md) — the guided first-paper flow.

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) to contribute and [SECURITY.md](SECURITY.md)
to report a vulnerability privately.

## License

The Daily Tea is available under the [GNU AGPL-3.0-only](LICENSE). Third-party
models, fonts and other assets retain their own licenses; see the
[third-party asset inventory](docs/third-party-assets.md).
