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
runtime (Docker Desktop, OrbStack, Colima, or Podman).

```bash
# 1. Dependencies
uv sync
cd frontend && npm install && cd ..

# 2. Configuration
cp .env.example .env
#    Then set SECRETS_KEY. Generate one:
#    python3 -c 'import secrets; print(secrets.token_urlsafe(48))'
#
#    For local development, these point at the container below:
#      DATABASE_URL=postgresql://dailytea:dailytea@localhost:5432/dailytea
#      DATABASE_DIRECT_URL=postgresql://dailytea:dailytea@localhost:5432/dailytea

# 3. Database
docker compose up -d postgres

# 4. Run (two terminals)
uv run uvicorn app.main:app --reload     # API on :8000
cd frontend && npm run dev               # Web on :5173
```

Open <http://localhost:5173>.

There is no separate migration step during development: the API applies
migrations on start. To run them explicitly, use
`uv run python scripts/migrate.py`.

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
