# The Daily Tea

A finite, transparent, user-configured, self-hostable newspaper-style aggregator.

Sources you care about — Substacks, feeds, package deliveries — are composed on
a schedule you set into an **edition** with a beginning and an end. No infinite
scroll. Every item can answer "why am I here?", and every omission can answer
"why was I left out?"

Full design: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). Read it before
changing anything; it defines the conventions this repository follows.

## Setup

Requires [uv](https://docs.astral.sh/uv/), Node.js 24+, and a Docker-compatible
runtime (Docker Desktop, OrbStack, Colima, or Podman). The script checks all
three and prints the install command for anything missing.

```bash
uv run python scripts/setup.py
```

That one command installs the pinned Python, syncs dependencies, creates `.env`
with a generated `SECRETS_KEY`, starts Postgres, and then **verifies** by running
the test suite and the architecture contracts. It is safe to re-run, so it doubles
as a health check:

```bash
make setup-check      # report what is missing, change nothing
make setup            # same as the command above
```

Then start the two development servers:

```bash
uv run uvicorn app.main:app --reload     # API on :8000
cd frontend && npm run dev               # Web on :5173
```

Open <http://localhost:5173>.

There is no separate migration step during development: the API applies
migrations on start. To run them explicitly, use
`uv run python scripts/migrate.py`.

<details>
<summary>Doing it by hand</summary>

```bash
uv python install            # the version pinned in .python-version
uv sync --all-groups         # --all-groups includes ruff, pyrefly, pytest
cd frontend && npm ci && cd ..
cp .env.example .env         # then set SECRETS_KEY; generate one with:
                             # python3 -c 'import secrets; print(secrets.token_urlsafe(48))'
docker compose up -d postgres
```

</details>

### Using Supabase instead of the container

§4 permits a hosted Postgres in development. Supabase works, with two caveats:

- `DATABASE_DIRECT_URL` is **required**. A transaction-mode pooler (port 6543)
  cannot hold the advisory lock that serialises migrations (§13). Set it to the
  direct connection on port 5432.
- Use a **separate database for tests**. A shared one causes migration
  collisions and two workers claiming the same jobs (§13).

## Development

Each developer runs their own database. Docker is a convenience, not a
requirement; a locally installed Postgres works too.

| Command | What it does |
|---|---|
| `make verify-fast` | The loop before every commit: linters, type checks, fast tests |
| `make verify-full` | Everything CI runs before a PR |
| `make check-scaffold` | Reports which Foundation pieces exist and which are missing |
| `make docs` | Regenerates the OpenAPI schema and TypeScript client |
| `make harness-digest` | Summarises recent engineering lessons |

`make verify-fast` fails while the project is incomplete, naming the missing
pieces and the plan step that delivers them. That is deliberate: a red loop
tells you something real.

## Releases and self-hosting

Development is native. Releases are container images, built and booted by CI on
every pull request so the Dockerfiles cannot rot (§13).

```bash
docker compose --profile app up -d     # the whole stack
```

The bundled Postgres sits behind a profile, so an operator can point at any
remote database through `DATABASE_URL` instead.

Two things to know before exposing an instance publicly:

1. **Change `SIGNUP_MODE`.** The default is `open`, which lets anyone who can
   reach the instance create an account, and every user can make the server
   fetch URLs.
2. **Back up `SECRETS_KEY` separately from the database.** Without it, stored
   source secrets are unrecoverable.

TLS, the reverse proxy, and backups are operator responsibilities (§13). Only
the web service is exposed; the API stays on the internal network.

## Layout

```text
backend/     FastAPI app, worker, migrations, tests
frontend/    SvelteKit app (server-rendered, Tailwind v4)
plugins/     First-party plugins (rss, web_scrape)
scripts/     Migration runner, OpenAPI export, catalog and layout validators
catalog/     Versioned starter sources (§11)
layouts/     Layout presets: front_page, single_column, compact (§9)
docs/        ARCHITECTURE.md, KNOWN-ISSUES.md
harness/     Agentic engineering harness: rules, tasks, memory
```

`AGENTS.md` covers contributor conventions and the invariants that must not be
broken.
