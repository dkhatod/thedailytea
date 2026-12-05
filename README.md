# The Daily Tea

The Daily Tea turns sources you choose into a newspaper you can read from
beginning to end. It collects feeds and other sources, then composes them into
editions on your schedule. There is no infinite scroll. You can inspect why an
item appeared or was left out.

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

```bash
docker compose --profile app up -d --build
```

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

Run setup from the repository root. It installs the required tools and asks
where to connect the app and test databases. A local Postgres container is the
default.

```bash
python3 scripts/fetch_core_models.py  # picture models, verified by SHA-256
make setup
```

Start the API, web app and worker in separate terminals:

```bash
make dev-api
make dev-web
make dev-worker
```

Open <http://127.0.0.1:5173>. The worker processes source refreshes and first
editions; without it, onboarding jobs remain queued.

The [development setup guide](docs/development-setup.md) covers manual setup,
remote databases, test databases and verification commands. For the system's
rules and architecture, start with [Architecture](docs/ARCHITECTURE.md) and
[AGENTS.md](AGENTS.md).

## Documentation

- [Documentation index](docs/README.md) — architecture, data model, plugins and composition.
- [Spotify](docs/connect-spotify.md) — connect an account and configure redirects.
- [Testing and deployment](docs/testing-and-deployment.md) — checks, storage and operator responsibilities.
- [Onboarding guide](docs/onboarding/index.html) — a walkthrough of the system and its current state.

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) to contribute and [SECURITY.md](SECURITY.md)
to report a vulnerability privately.

## License

The Daily Tea is available under the [GNU AGPL-3.0-only](LICENSE). Third-party
models, fonts and other assets retain their own licenses; see the
[third-party asset inventory](docs/third-party-assets.md).
