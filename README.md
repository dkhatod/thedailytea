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
uv run uvicorn app.main:create_app --factory --reload     # API on :8000
cd frontend && npm run dev               # Web on :5173
```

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
```

</details>

### Choosing a database

**A local container is the default.** `setup.py` starts it for you, and
`docker compose up -d postgres` starts it by hand. You do not have to think
about it.

**The shared cloud database is optional, and it is a test box.** Use it to
skip Docker, to check a migration against the team's runtime, or to reproduce
something that only happens there. Do not treat it as your development
database: it is shared, its contents are disposable, and someone may truncate
it without telling you.

Neither choice is required of you. Nothing in the workflow depends on which
one you pick, and no task belongs to one of them.

**Switching takes one command.** Both database URLs are already in `.env`, one
active and one commented out. `.env.example` defines `dbcloud` and `dblocal`
shell functions that swap the comment markers. Save them in your shell profile
and switching becomes:

```bash
dbcloud    # use the shared cloud database
dblocal    # go back to the local container
```

To switch by hand, comment out one URL and uncomment the other. Change
`DATABASE_URL` **and** `DATABASE_DIRECT_URL` together: they are a pair, and a
mismatch sends migrations to a different database than the app reads. Both
functions already do this correctly.

Restart the API after switching. The Postgres container does not need
restarting, and nothing else changes.

Two caveats about the cloud database:

- `DATABASE_DIRECT_URL` is **required** when the host is a transaction-mode
  pooler (Supabase port 6543, and similar). The pooler cannot hold the
  advisory lock that serialises migrations
  (`docs/testing-and-deployment.md`, Deployment). Set it to the direct
  connection on port 5432.
- CI uses its own database. Do not point CI at the shared instance. Test data
  would pollute it, and CI migrations would race yours.

## Understanding the system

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
| `make verify-fast` | The loop before every commit: linters, type checks, fast tests |
| `make verify-full` | Everything CI runs before a PR |
| `make check-scaffold` | Reports which Foundation pieces exist and which are missing |
| `make docs` | Regenerates the OpenAPI schema and TypeScript client |
| `make harness-digest` | Summarises recent engineering lessons |

`make verify-fast` fails while the project is incomplete, naming the missing
pieces and the plan step that delivers them. That is deliberate: a red loop
tells you something real.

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
