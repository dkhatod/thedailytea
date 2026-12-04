# The Daily Tea

A finite, transparent, user-configured, self-hostable newspaper-style aggregator.

Sources you care about — Substacks, feeds, package deliveries — are composed on
a schedule you set into an **edition** with a beginning and an end. No infinite
scroll. Every item can answer "why am I here?", and every omission can answer
"why was I left out?"

Full design: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). Read it before
changing anything; it defines the conventions this repository follows.

## What it is, in one paragraph

A user creates a **paper**. A paper links **sources**, which are plugin
instances with config. A background **worker** fetches each source into a
**pool** of immutable item versions. A **composer** selects from the pool into
an immutable **edition**. The UI reads editions, never the pool. That is the
whole shape. Everything else is auth, layout, or a reserved seam.

## Setup

No prerequisites: `make setup` installs [uv](https://docs.astral.sh/uv/) and
Node.js 26+ if you do not already have them, then does the full setup. A
Docker-compatible runtime (Docker Desktop, OrbStack, Colima, or Podman) is
needed **only** if you choose a local container. The script says which answer
required it, and never inspects Docker when your answers do not need it.

```bash
make setup
```

It asks two questions — where the app connects, and where the disposable test
suite connects — then installs the pinned Python, syncs dependencies, creates
`.env` with a generated `SECRETS_KEY`, brings up whatever you asked for, and
**verifies** by running the test suite and the architecture contracts. It is
safe to re-run, so it doubles as a health check:

```bash
make setup-check      # report what is missing, change nothing
```

A piped or agent-driven run never blocks on stdin. Answer with flags instead:

```bash
uv run python scripts/setup.py --db local --test-db docker      # the default
uv run python scripts/setup.py --db cloud --database-url postgresql://...
uv run python scripts/setup.py --db cloud --test-db skip        # no Docker at all
```

Then start the API, web app, and background worker in three separate terminals:

```bash
make dev-api     # API on :env.API_PORT (default: 8000)
make dev-web     # Web on :env.WEB_PORT (default: 5173)
make dev-worker  # Processes queued source refresh and edition jobs
```

The worker is required to process first-edition jobs. If you only start the API
and web app, onboarding remains queued. (Or run them by hand: `uv run uvicorn
app.main:create_app --factory --reload`, `cd frontend && npm run dev`, and
`RUN_WORKER=1 uv run python -m app.worker`.)

`make dev-worker` enables local performance telemetry in the private
`harness-local/performance/` directory. Set `TDT_PERFORMANCE_DIR` to use another
private directory, or set it to an empty value to disable recording. Starting the
worker by hand does not enable telemetry unless this variable is set.

Open <http://localhost:5173>.

Apply migrations once per database:

```bash
uv run python scripts/migrate.py
```

The API does not migrate on start; the `compose --profile app` flow runs this
in its `migrate` service before the API and worker boot.

<details>
<summary>Doing it by hand</summary>

```bash
uv python install            # the version pinned in .python-version
uv sync --all-groups         # --all-groups includes ruff, pyrefly, pytest
cd frontend && npm ci && cd ..
cp .env.example .env         # then set SECRETS_KEY; generate one with:
                             # python3 -c 'import secrets; print(secrets.token_urlsafe(48))'
docker compose up -d postgres

# Optional, for the slow suite: a disposable test database.
docker compose exec postgres psql -U dailytea -d postgres \
  -c 'CREATE DATABASE dailytea_test OWNER dailytea;'
DATABASE_URL=postgresql://dailytea:dailytea@localhost:5432/dailytea_test \
  uv run python scripts/migrate.py
```

</details>

### Choosing a database

Two independent choices, because they answer different questions.

**Where the app connects.**

- **A local container is the default.** `setup.py` fetches the `postgres:17`
  image, starts it, and writes the matching URLs. It asks for the user,
  password, database name and port, and stores them as `POSTGRES_*` in `.env`
  (`compose.yaml` reads those, so the two can never disagree).
- **A cloud or remote Postgres** means no container. Pass the connection
  string: nothing is provisioned, and no vendor API key is involved. Add
  `--direct-database-url` when the main URL is a transaction-mode pooler,
  because migrations need a direct or session connection for the advisory
  lock.

**Where the disposable test suite connects.** The `slow` suite covers
repositories, auth, sessions, migrations and the §2 last-admin guardrail.

- **A local Docker database** — the default when the app is local. `setup.py`
  creates, resets and migrates `<db>_test`. This is the only combination that
  gives you that coverage locally.
- **Skip it** — `TEST_DATABASE_URL` is left unset and the slow suite skips.
  `verify-fast` is unaffected, and CI always runs the full suite against its
  own Postgres.
- **Your own URL** — migrated, never dropped.

A separate test database buys honest coverage, not safety. The tests roll back
and delete only the rows they create, but the last-admin tests assert a
**global** count of enabled admins and skip when one exists. Point them at a
database that has an admin and you silently lose that check.

**Switching is re-running setup with a different answer.** It rewrites the URLs
in `.env`; restart the API afterwards.

```bash
uv run python scripts/setup.py --db cloud --test-db docker
uv run python scripts/setup.py --db local
```

To switch by hand, change `DATABASE_URL` **and** `DATABASE_DIRECT_URL`
together: they are a pair, and a mismatch sends migrations to a different
database than the app reads.

Two caveats about a cloud database:

- `DATABASE_DIRECT_URL` is **required** when the host is a transaction-mode
  pooler (Supabase port 6543, and similar); `setup.py` warns when it sees one.
  The pooler cannot hold the advisory lock that serialises migrations
  (`docs/testing-and-deployment.md`, Deployment). Set it to the direct
  connection on port 5432.
- CI uses its own database. Do not point CI at a shared instance. Test data
  would pollute it, and CI migrations would race yours.

## Understanding the system

New to the repository? Start with the [onboarding guide](docs/onboarding/index.html) — a self-contained HTML walk-through of the system, the golden path, and the current state of the code.

Start at [`docs/README.md`](docs/README.md). It indexes every document and says
which one owns which topic.

The short version, in order:

1. `docs/ARCHITECTURE.md` — the shape of the system. Purpose, principles,
   glossary, system overview.
2. `docs/data-model.md` — the invariants and the retention rules.
3. `docs/schema.md` — the tables and the ER diagram. Everything else is built
   on this.
4. `docs/plugins.md` — how a plugin fetches and normalizes items.
5. `docs/composition.md` — how the composer turns the pool into an edition.

`docs/decisions.md` explains why each choice was made. Short entries. Read it
when something seems odd. Everything else in `docs/` is reference.

## Development

Development runs against a **local Postgres container** by default. You do not
have to own a database, and you do not have to run one: `setup.py` starts it,
and `docker compose up -d postgres` does the same by hand. See "Choosing a
database" above to point at the shared cloud database instead.

The reason local is the default is not isolation for its own sake. It is that a
shared development database makes the failure modes ambiguous: you cannot tell
your migration from a teammate's, and you cannot tell your job from theirs. A
local database removes the question. The cloud database is still there for
testing against the real runtime.

**One worker per database.** `FOR UPDATE SKIP LOCKED` stops two workers from
doing the same job. It does not stop one worker from claiming another
developer's job. On a shared database that looks like broken code: your
teammate's worker consumed the job, so your run reports nothing.

The worker entry point refuses to start unless `RUN_WORKER=1` is set:

```bash
RUN_WORKER=1 uv run python -m app.worker
```

**What that guard does and does not do.** It is a speed bump, not enforcement.
It cannot detect another worker, so it does not stop two people from running
one each. What it stops is a worker starting *by accident*: a script that
iterates over modules, an IDE run button, or a stray command should not begin
claiming jobs. Starting a worker stays a deliberate act.

Two consequences follow:

- **The container always sets it.** `compose.yaml` sets `RUN_WORKER=1` on the
  `worker` service, so a deployment never needs to think about it. If you
  self-host without our compose file, set it in your unit file. A worker that
  exits 2 with this message is doing its job, not malfunctioning.
- **Your own database is the real protection.** The guard does not stop
teammate collisions; a private database does, which is why local is the
default above.

| Command | What it does |
|---|---|
| `make setup-browsers` | Explicitly install Playwright browsers for local E2E tests |
| `make verify-docs` | Harness checks and tests for docs-only task review |
| `make verify-fast` | Code review gate: linters, type checks, fast tests |
| `make verify-full` | Fast checks, slow Python tests, Vitest and Playwright; CI also checks OpenAPI drift and Docker boot |
| `make check-scaffold` | Reports which Foundation pieces exist and which are missing |
| `make docs` | Regenerates the OpenAPI schema and TypeScript client |
| `make harness-digest` | Summarises recent engineering lessons |

Run relevant regression checks during implementation and complete verification on
the final revision before merge. CI excludes some browser tests; run those
locally as well. Browser installation is a separate setup step; routine tests
do not download browsers.

## Anti-patterns

These are the mistakes that get PRs rejected. Read them once before you write
code.

- **Do not update `item_versions` or `editions`.** Append-only.
  See `docs/schema.md`.
- **Do not write a repository query without a `user_id` scope.** Another
  user's resource returns 404, not 403.
- **Do not import services into a plugin.** The plugin SDK and `ctx.http`
  only. See `docs/plugins.md`.
- **Do not return prose reasons.** Reasons are `{kind, code, params}`.
  See `docs/composition.md`.
- **Do not bypass the fetch layer.** No `httpx`, `requests`, or `urllib` in
  a plugin.
- **Do not add a new layout `style` value.** The enum is closed
  (`lead`, `list`, `grid`, `compact`).
- **Do not add a new composer stage.** The stage list is closed. An ADR is
  required.
- **Do not log secrets or item content.**
- **Do not talk to FastAPI from the browser.** SvelteKit only.

If a doc is wrong, fix it in the same PR as the code that made it wrong.

## Releases and self-hosting

Development is native. Releases are container images, built and booted by CI on
every pull request so the Dockerfiles cannot rot
(`docs/testing-and-deployment.md`, Deployment).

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

TLS, the reverse proxy, and backups are operator responsibilities
(`docs/testing-and-deployment.md`, Operator responsibilities). Only the web
service is exposed; the API stays on the internal network.

## Layout

```text
backend/     FastAPI app, worker, migrations, tests
frontend/    SvelteKit app (server-rendered, Tailwind v4)
plugins/     First-party plugins (rss)
scripts/     Setup, migration runner, scaffold checker
docs/        ARCHITECTURE.md, schema.md, KNOWN-ISSUES.md
harness/     Agentic engineering harness: rules, tasks, memory
```

`scripts/` grows with the project: the OpenAPI export, catalog and layout
validators land with the API and onboarding sub-projects, as do `catalog/`
and `layouts/` (`docs/onboarding.md`, `docs/layout-and-rendering.md`).

`AGENTS.md` covers contributor conventions and the invariants that must not be
broken.
