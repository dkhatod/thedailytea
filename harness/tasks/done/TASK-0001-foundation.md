---
id: TASK-001
title: "Foundation sub-project: repo, tooling, CI, database, auth, roles, config"
owner: dkhatod
branch: foundation/repo-scaffold
status: IN_PROGRESS
subproject: foundation
created: "2026-10-07"
updated: "2026-10-07"
---

## PLAN — Foundation (§14.1)

Scope source: `docs/ARCHITECTURE.md` §4 (stack), §5 (layering), §7 (data model),
§10 (auth/config), §13 (CI gates, deployment).

This plan covers **sub-project 1 of 5** only: repo, tooling, CI, database,
migrations, auth, roles, config. It ships no product feature. Its job is to make
the invariants in §5, §7 and §13 mechanically enforced *before* domain code
exists, because those are the things that are cheap now and painful to retrofit.

## Decisions already taken

| Decision | Choice | Rationale |
|---|---|---|
| DB driver (open item §16) | **psycopg 3, async** (`psycopg[binary,pool]`) | One driver serves Alembic (sync mode) and the app (async mode). No asyncpg. Keeps dep count lean per principle 7. |
| Plugin folders in first commit | **Yes** | The `import-linter` plugin boundary must exist before any code can violate it. |
| Postgres in tests | **Real Postgres, never SQLite** | §13. `SKIP_LOCKED`, `RESTRICT`, advisory locks are Postgres semantics. |
| Package manager | `uv` workspaces not used; single `pyproject.toml` at repo root, `backend/` as the package root | §4. One app, one lockfile. |

## Target tree

```text
thedailytea/
├─ backend/
│  ├─ app/
│  │  ├─ __init__.py
│  │  ├─ main.py             # FastAPI entry — /healthz, /readyz, /v1 router mount
│  │  ├─ worker.py           # worker entry — heartbeat loop, job registry (stub)
│  │  ├─ config.py           # typed env settings, fail-fast  (§10)
│  │  ├─ db.py               # async engine + session factory
│  │  ├─ core/               # auth, sources, ingestion, editions, layout
│  │  │  └─ __init__.py
│  │  ├─ features/           # EMPTY in MVP. Seam only (§12).
│  │  │  └─ __init__.py
│  │  ├─ plugins/
│  │  │  ├─ sdk.py           # Item, FetchResult, FetchContext, PluginManifest
│  │  │  ├─ manifest.py      # plugin.toml load + validation
│  │  │  └─ host.py          # discovery from PLUGINS_DIR, load, report status
│  │  ├─ services/           # domain logic (empty)
│  │  ├─ repositories/       # only SQL toucher; user_id-scoped (empty)
│  │  ├─ models/             # SQLAlchemy 2.0 ORM (empty)
│  │  ├─ schemas/            # Pydantic request/response (empty)
│  │  ├─ fetch/              # shared fetch layer (empty, §6)
│  │  ├─ composition/        # composer (empty, §8)
│  │  ├─ rankers/            # ranker protocol (empty, §8)
│  │  └─ api/
│  │     └─ v1/              # route modules
│  ├─ migrations/            # Alembic env.py + versions/
│  │  └─ versions/
│  └─ tests/
│     ├─ conftest.py         # per-test schema, real Postgres
│     └─ test_health.py
├─ plugins/
│  └─ rss/                   # plugin.toml + rss/__init__.py with fetch() stub
├─ frontend/                 # SvelteKit + Tailwind v4 (deferred to step 12)
├─ catalog/                  # versioned starter entries (§11)
├─ layouts/                  # front_page.json, single_column.json, compact.json (§9)
├─ scripts/
│  ├─ export_openapi.py
│  ├─ validate_catalog.py
│  └─ validate_layouts.py
├─ .github/workflows/ci.yaml
├─ compose.yaml              # postgres always; api/worker/web behind profiles
├─ pyproject.toml
├─ importlinter.ini          # or [tool.importlinter] in pyproject
├─ openapi.json              # committed, drift-checked
└─ Makefile                  # EXISTS already
```

## Ordered steps

Each step ends with a commit that leaves `make verify-fast` green. Steps 1–4 are
one PR; 5–8 are a second; 9–13 a third.

### Step 1 — `pyproject.toml`  [DONE]
Dependencies: `fastapi`, `uvicorn[standard]`, `pydantic-settings`, `sqlalchemy[asyncio]>=2.0`,
`psycopg[binary,pool]`, `alembic`, `argon2-cffi`, `httpx`.
Dev: `pytest`, `pytest-asyncio`, `ruff`, `pyrefly`, `import-linter`, `testcontainers` (optional).
Configure `ruff` (line length, isort, pyupgrade), `pytest` markers (`slow`), `asyncio_mode = "auto"`.
Run `uv lock`.

**Landed.** 59 packages locked. Deviations from the draft above:

1. **`import-linter` contracts moved from step 8 into step 1.** `uv run import-linter`
   with no subcommand prints help and **exits 0**; so does an empty contract set. That is a
   false green of exactly the kind Finding 4 was about. `make verify-fast` now runs
   `import-linter lint`, and 5 contracts guarding §5 ship now. Verified by probe: a plugin
   importing `app.repositories` gives `Contracts: 4 kept, 1 broken`, exit 1.
2. **Layer packages created now** (`core`, `features`, `plugins`, `services`,
   `repositories`, `models`, `schemas`, `fetch`, `composition`, `rankers`, `api`, `api/v1`).
   An empty `__init__.py` is what makes a contract enforceable; the alternative is
   contracts that silently match nothing.
3. **Added `ruff format --check`** to `verify-fast`. It found 2 unformatted files on first
   run, so it is a gate that bites.
4. **Added `[tool.pyright] venvPath`/`venv`** so editors resolve third-party imports from
   uv's `.venv`.
5. **`backend/tests/test_architecture.py`** (11 tests) makes the architecture gates
   self-checking: contract set is non-empty, required contracts exist, every
   `source_modules` entry resolves, the layer list matches the plan, `features/` stays
   empty, and each entry point that appears must be covered by a contract.

Known cosmetic issue: the editor LSP reports `Import "pytest" could not be resolved` in
`test_architecture.py`. It is stale — `uv run pytest` collects and passes 11 tests, and
`uv run pyrefly check .` reports 0 errors. Not a code defect.

### Step 2 — `app/config.py`  [DONE]
One `Settings(BaseSettings)` object. Required with no defaults: `DATABASE_URL`,
`SECRETS_KEY`. Defaulted: `DATABASE_DIRECT_URL` (= `DATABASE_URL`), `SIGNUP_MODE=open`,
`PLUGINS_DIR=""`, `MODELS_DIR=""`, and the caps (§10). **Fail-fast**: raise at import
if `SECRETS_KEY` is missing or under 32 bytes. Test: `tests/test_config.py` asserts
a missing key raises.

**Landed**, with 50 tests. Four defects found while testing:

1. **`SECRETS_KEY` was validated inside pydantic, which leaks it.** Pydantic appends
   `input_value='<the key>'` to every `ValidationError`, so a short key would have been
   written to logs (§13). The check now raises `SecretsKeyTooShort` outside pydantic's
   error formatter. A second edit had dropped the `@model_validator` decorator, so the
   check initially never ran at all — the test caught that too.
2. **`extra="forbid"` does not reject unknown environment variables.** pydantic-settings
   filters the environment to known field names *before* validation, so a typo like
   `TDT_DATABSE_URL` fell back to its default silently. §10 requires fail-fast, so
   `TDT_`-prefixed names are now checked explicitly. Only that prefix is policed: the
   bare names (`DATABASE_URL`, ...) collide with unrelated tooling in a developer shell.
3. **Two tests could not fail.** One used a 32-character "too short" key and another a
   36-byte "short" one; both were over the limit, so neither exercised the rule its name
   claimed. Fixed, and a byte-vs-character test added.
4. **`.gitignore` had a bare `models/`** (for local decision models, §12) which also
   matched `backend/app/models/` — an application layer from §5. The package was created
   but silently never committed, and **a pristine clone failed `test_layers_match_plan`**.
   Now anchored as `/models/`. Found by cloning the repo rather than trusting the working
   tree.

Note: the editor LSP reports `reportMissingImports` for `pydantic`, `pytest` and
`app.config`. It is stale cache. Pyright run directly in a fresh process reports 0 errors
and 0 `reportMissingImports` for the same files, and Pyrefly reports 0 errors.

### Step 3 — `app/db.py` + Alembic  [DONE]
Async engine on `DATABASE_URL`; Alembic runs on `DATABASE_DIRECT_URL` in sync mode
(§13, pooled-connection rule). `alembic.ini` reads the URL from the settings object,
not a literal. `migrations/env.py` uses `target_metadata = Base.metadata`.
Guard migration runs with a **Postgres advisory lock** (§13) in a small
`scripts/migrate.py` wrapper.

**Landed.** Deviations and findings:

1. **Pooler handling resolved the §16 open item.** psycopg 3 in async and sync modes,
   with `prepare_threshold=None` on both engines. Upstream docs
   (psycopg.org prepared-statements) are explicit that a transaction pooler is
   incompatible with prepared statements unless PgBouncer 1.22+ *and* libpq 17+.
   Relying on that is wrong for a self-hostable app, so preparation is off.
   Verified by intercepting `psycopg.AsyncConnection.connect`: the driver really
   receives `prepare_threshold=None`.
2. **Lock logic moved into `app/migrations.py`.** Having `backend/tests/` import a
   file in `scripts/` failed Pyrefly (`Cannot find module 'migrate'`), because
   `scripts/` is not an import root. The module is now importable; `scripts/migrate.py`
   is a thin CLI.
3. **`alembic.ini` deliberately sets no `sqlalchemy.url`**, and a test asserts that.
   A URL there would be a credential in git (§10).
4. **Pooled-URL warning added.** Running migrations against port 6543 provides no
   lock protection; the runner says so rather than giving false confidence.
5. **`pyrightconfig.json` added** alongside `[tool.pyright]`.

**Resolved (see step 4):** migration applied to a live database — pristine local
container and a scratch old-shape database, both upgrade clean.

See `docs/KNOWN-ISSUES.md` for the false LSP import warnings and their cause.

### Step 4 — First migration: `users`, `sessions`  [DONE]
UUID PKs, `timestamptz`. `users`: email (unique, citext or lower-unique index),
password_hash, timezone, interests text[], role, onboarded_at, disabled flag.
`sessions`: hashed token, user FK, expiry, last_seen.
Bring up Postgres with `docker compose up -d postgres`, then `alembic upgrade head`.

**Landed** (superseded in shape by ADR-0001: username primary, email optional). Two
path bugs found and fixed while verifying against real databases:

1. **Pristine databases.** The migration assumed `users` already existed (every real
   database so far had been hand-built from `docs/schema.md`), so a brand-new local
   container failed on the first `ALTER TABLE`. Step 0 now creates `users` and
   `sessions` from schema.md §3.1 when absent. Verified: empty local DB upgrades
clean, `\dt` lists `users`, `sessions`.
2. **Constraint-index drop.** A hand-built `UNIQUE email` creates a *constraint*
   index named `users_email_key`; `DROP INDEX` on it fails. The rename path now
drops the constraint first, then any standalone index. Verified against a scratch
   old-shape database.

Both paths exercised against live Postgres; the `DATABASE_URL`-pending item from
step 3 is closed.

### Step 5 — `app/plugins/sdk.py` and `sdk` layout  [DONE]
`Item`, `FetchResult`, `FetchContext`, `TypedFailure`, `PluginManifest`.
`fetch(ctx, config) -> FetchResult` is the single entry point (§6). `ctx` exposes
`http`, `state`, `log`, `now` — as a Protocol with no DB handle anywhere in the type.
This is the load-bearing file for RULE-003.

**Landed.** 12 tests in `backend/tests/test_plugins_sdk.py`. The RULE-003 half is
mechanical, not aspirational: `test_context_protocol_has_exactly_four_members`
asserts the Protocol's member set is exactly `{http, state, log, now}`, so adding
a fifth member (a DB handle, a clock, a settings object) fails the suite. Two
design decisions made here:

1. **`log` is `Callable[..., None]`, not a logger object.** A logger instance is a
   stateful host object; a callable is the whole contract a plugin needs.
2. **`SDK_VERSION = "1.0.0"` lives in the SDK.** Step 6's manifest validator
   checks a plugin's `sdk` range against it; the version belongs to the contract,
   not to the host.

Self-contained per the import-linter contract: no import from `app.config`,
`app.db` or any other layer (verified by `make verify-fast`).

### Step 6 — `app/plugins/manifest.py` + `host.py`  [DONE]
Parse `plugin.toml` with `tomllib`, validate `sdk` version range, `produces`,
`data_class`, reserved fields. Host scans built-ins then `PLUGINS_DIR`. A plugin that
fails to validate is recorded as skipped, never fatal (§6).

**Landed.** 20 tests (`test_plugins_manifest.py`, `test_plugins_host.py`).
Decisions made here:

1. **`sdk` range checked by a small hand-rolled parser** (op + dotted numeric
   version, comma clauses). No `packaging` dependency: the doc's range syntax
   is two comparators, and principle 7 is about dep count.
2. **Unknown manifest fields are rejected.** A typo'd `capabilies` must not
   silently pass; fail fast, be explicit.
3. **Duplicate id: built-in wins**, the later one is skipped with reason.
   Built-ins scan first, so an operator plugin cannot shadow a first-party one.
4. **Import crash = skipped, not fatal.** `exec_module` is wrapped: an operator
   plugin that crashes at import must not take down the worker (§7).
5. **Host writes no DB.** Step 9's worker records loaded/skipped into the
   `plugins` table; the host returns data, step 9 persists it.

### Step 7 — `plugins/rss/` first-party skeleton  [DONE]
`plugin.toml` (id `rss`, sdk `>=1.0,<2.0`, produces `article@1`, data_class `public`)
plus a `fetch()` that returns `TypedFailure("unreachable")`. Not implemented yet —
sub-project 2 fills it. Its purpose is to prove the loader works and the boundary holds.

**Landed.** `plugins/rss/plugin.toml` + `plugins/rss/rss/__init__.py`. Proof test
in `test_plugins_host.py::test_repo_builtin_rss_plugin_loads`: the host loads the
real repo plugin from `plugins/`, and `fetch()` returns the typed failure. The stub
imports `app.plugins.sdk` only (RULE-003).

### Step 8 — `importlinter` contracts  [MOVED TO STEP 1]
Shipped in step 1 as `[tool.importlinter]` in `pyproject.toml`. No `importlinter.ini`
file is created: `import-linter` reads the `pyproject.toml` table natively. Five
`forbidden` contracts guard §5, backed by `backend/tests/test_architecture.py`.

### Step 9 — `app/main.py`, `app/worker.py`  [DONE]
`main.py`: FastAPI app, `/healthz` (liveness) and `/readyz` (DB round-trip +
migration head check) unauthenticated (§10). Structured JSON logging with a request
ID; a redaction filter that must never be bypassed (§13). No secret/content logging.
`worker.py`: boots, writes a `worker_heartbeat` row, registers the plugin host, then
sleeps. A `worker_heartbeat` migration lands here.

**Landed.** 12 fast tests + 1 slow (`readyz` 200 against live Postgres).
Decisions made here:

1. **Host binds `127.0.0.1` by default.** The API is on the internal network (§5);
   containers set `TDT_API_HOST`. Binding 0.0.0.0 from a laptop would expose it.
2. **Redaction filter attached at the root logger.** That is the "never bypassed"
   half of §13: records on child loggers propagate through it. Pattern set is
   deliberately small (Bearer tokens, credential assignments) — masks the common
   accidents, not arbitrary content.
3. **`readyz` checks the alembic head**, not just `SELECT 1`. A stale database is
   not ready; the check reads the script directory, so it catches a partially
   migrated box.
4. **Architecture contract updated** to cover `app.main` and `app.worker`
   (`test_entry_point_contract_is_complete` enforces it).

### Step 10 — `app/core/auth/`  [DONE]
Argon2id hashing, min length 12, no composition rules (§10). Session create/verify/
revoke with a 256-bit token, hash-only storage. `AuthProvider` Protocol with the
single password implementation. `users.role` check as a FastAPI dependency.
**A hidden UI link is not a permission** — the dependency is the gate.
Tests: uniform failure responses, password change revokes other sessions, last-admin
guardrail.

**Landed.** 26 fast tests + 24 against real Postgres. Decisions made here:

1. **Argon2id via `argon2-cffi`**, not `passlib` or hand-rolled `scrypt`. Taken
   with the user; the tradeoff was presented first (principle 7). Library
   defaults clear the OWASP floor, and parameters are encoded per-hash so
   raising them later does not invalidate stored passwords.
2. **Session tokens use SHA-256, not Argon2.** The token is 256 bits of CSPRNG
   output, so it is not guessable; a work factor would add ~100 ms per
   authenticated request for no security gain. Passwords are the opposite case.
3. **Two session clocks — idle *and* absolute.** Sliding expiry alone means a
   session used daily never ends, so a stolen cookie stays valid forever.
   `next_expiry` clamps to the absolute cap so the stored value cannot lie.
4. **`AuthProvider` is a Protocol with a deliberately tiny surface**: turn a
   credential into a user id. Session lifetime, revocation and roles are not
   provider concerns — they are identical however a user authenticated.
5. **Corrected: the identifier is `username`, not email.** The original plan
   text said "email+password"; ADR-0001 made username primary and email
   optional. The implementation follows the ADR.

**Deferred to step 11 (deliberate, not an oversight):** `service.py` runs raw
SQL directly. Step 11's `BaseRepository` was expected to absorb all of it.
Outcome: only the *user-scoped* queries moved (session list/revoke). The
pre-auth (`verify_session`), global (`purge_expired_sessions`) and admin
(`set_role`, `disable_user`) queries have no `user_id` to scope by, so they stay
in the service and are documented as named exceptions. See step 11.

### Step 11 — Repository scoping + invariant tests  [DONE]
`BaseRepository` that requires a `user_id` at construction. Test harness that seeds
two users and asserts every read path returns 404 (not 403) for the other's rows
(§7). Add the **retention registry** stub and the introspection test that fails when
a table referencing `item_versions` is missing from it (§12 reserved item 4) — the
table does not exist yet, so the test asserts the registry is consistent with an
empty set and will start biting in sub-project 3.

**Landed.** ADR-0002 (proposed). `BaseRepository(session, *, user_id)`,
`NotFoundError` (404) on the `AppError` base, `SessionRepository` (the first
subclass), `RETENTION_REGISTRY`. 2 fast tests + 8 database tests. Decisions
made here:

1. **Scoping is a constructor contract, not a query builder.** `user_id` is
   keyword-only with no default, so an unscoped repository cannot be built.
   Rejected a generic `get(id)` helper and SQLAlchemy `Table` metadata as
   heavier than the current need (ADR-0002, alternatives).
2. **404, not 403, is mechanical.** A scoped query that matches nothing raises
   `NotFoundError`, the same error whether the row is absent or another user's.
3. **Two sensors for the retention registry.** A fast check against the
   Alembic migrations (bites at the `verify-fast` task gate) and a slow check
   against live Postgres (bites in CI). Both assert an empty registry today.
4. **Only user-scoped SQL moved out of `service.py`.** It absorbs the session
   list/revoke queries. `verify_session` (token-keyed), `purge_expired_sessions`
   (global) and the admin role operations have no `user_id` and stay, each
   documented as a named exception.
5. **`AppError` is the shared error base.** `AuthError` and `RepositoryError`
   both derive from it, so the API error handler (a later step) catches one type
   and reads `code`/`http_status`.

**Test-harness note:** DB helpers now live in `backend/tests/support.py` and the
`database`/`session`/`cleanup` fixtures in `conftest.py`. `backend/tests/`
became a package (`__init__.py`) so Pyrefly can resolve `tests.support`; the
sibling-import alternative does not type-check.

### Step 12 — `compose.yaml` + Dockerfiles  [DONE]
`postgres` (pinned major version, §13) always on. `api`, `worker`, `web` behind a
profile. `api` and `worker` share one `backend` image with different commands (§5).
Store a named volume for the DB. `.env.example` documents `SECRETS_KEY`, `DATABASE_URL`,
`SIGNUP_MODE`, and **says to change signup mode before exposing the instance** (§10).

**Landed** (built ahead of the plan's ordering — noted in TASK-0003). Verified
in this session: `docker compose --profile app up -d --build` brings up all
five services, `/readyz` returns ok on 8000, web answers 200 on 3000.
Notes:

1. **The profile is `app`, not `full`** as the draft verification line said.
2. **`localhost` URLs in `.env` do not work inside the app profile** — the
   containers reach Postgres by service name. CI (and self-hosters) pass
   `DATABASE_URL` with host `postgres` explicitly; `.env.example` documents
   this.
3. `postgres` is pinned to 17 (`POSTGRES_INITDB_ARGS` locale C for
deterministic collation), bound to 127.0.0.1, named volume `postgres-data`.

### Step 13 — Frontend skeleton + OpenAPI drift + CI
SvelteKit + Tailwind v4, `/api/*` catch-all proxy (strips hop-by-hop headers, caps
body size, enforces the Origin check), CSP headers. `scripts/export_openapi.py` writes
`openapi.json`; `openapi-typescript` generates `frontend/src/lib/api/generated/`;
CI diffs both and fails on drift. `verify-full` gains Vitest, Playwright smoke,
and the Docker build-and-boot check that asserts `/readyz` (§13).

## Verification

```bash
make verify-fast     # ruff, pyrefly, import-linter, pytest -m "not slow", svelte-check
make verify-full     # + full pytest, vitest, playwright, drift check, docker boot
```

Step-level proof:
- Steps 1–4: `docker compose up -d postgres && uv run alembic upgrade head` exits 0; `\dt` lists `users`, `sessions`.
- Steps 5–8: `uv run lint-imports` exits 0; a deliberately bad import in a scratch plugin file makes it exit non-zero.
- Steps 9–11: `pytest backend/tests` exits 0 against a real Postgres.
- Step 12: `docker compose --profile app up -d --build` + `/readyz` 200 (verified 2026-10-08).
- Step 13: `make docs-drift` exits 0 when nothing changed.

## Non-goals

- Any ingestion, composition, layout-rendering or onboarding logic (§14.2–5).
- The composer, rankers, reasons, editions, retention — schema lands in sub-project 3.
- Decision models, `MODELS_DIR`, Clef/Jev (§12, post-MVP).
- OAuth, passkeys, outbound email, API tokens (§10 "not in the MVP").
- Sandboxing plugins. In-process, operator-trusted is accepted for v1 (§6).

## Blockers and findings

**FIXED (owner, 2026-10-07) — findings 1–3.** `harness/bin/harness` is now the real
path and the rules file is flattened to `harness/memory/rules/RULE-003-plugin-sdk-boundary.json`.
`recall --domain plugins` returns RULE-003. `.gitignore` covers `.DS_Store` and the local
harness dirs. **One residual gap:** the renamed `harness` file had no executable bit, so
`uv run harness/bin/harness` failed with "Permission denied". Fixed with `chmod +x` in this
commit.

**FIXED (this commit) — finding 4.** `make verify-fast`, `make verify-full` and the
`docs-*` targets ran tools against paths that do not exist yet, so the loop failed with
missing-file crashes that said nothing about what was actually wrong.

Fix: `scripts/check_scaffold.py` is now the first prerequisite of `verify-fast`, and the
`docs-*` targets delegate to it. It holds a table of the 25 Foundation pieces with the
owning step, prints what is missing per target, and exits non-zero with a pointer to this
plan. The `docs-openapi` recipe is commented out until step 13.

This keeps the loop **red for a real reason** ("step 9 not built") instead of training you
to ignore it. Verified: `make verify-fast` exits 2, `make check-scaffold` exits 2, both
report the step-by-step gap. **Remove a row from `PIECES` when its step lands.**

## Progress
- 2026-10-07: Plan written. Decisions taken: psycopg 3 async, plugin folders in first
  commit, real Postgres in tests. Four scaffold bugs found.
- 2026-10-07: Owner fixed findings 1–3 (harness path, rules path, .gitignore) and removed
  the empty-MVP-bullet open item from §16. Residual: `chmod +x harness/bin/harness`.
- 2026-10-07: Finding 4 fixed via `scripts/check_scaffold.py` wired into the Makefile.
  `verify-*` and `docs-*` now fail with an explicit step-by-step gap list.
- 2026-10-07: **Step 1 done.** `pyproject.toml` + `uv.lock` (59 packages), layer packages,
  `[tool.importlinter]` with 5 contracts, `[tool.pyright]` venv config, and
  `backend/tests/test_architecture.py` (11 tests). Two false-green traps closed
  (no-arg `import-linter`; empty contract set).
- 2026-10-07: **Git identity fixed.** No `user.name`/`user.email` was
  configured, so the commits used the local macOS account. Set them globally
  to the GitHub identity, then rewrote and force-pushed the two existing
  commits. Verified tree and message hashes unchanged.
- 2026-10-07: **Step 3 done.** `backend/app/db.py` (async + sync engines, pooler-safe),
  Alembic with the URL from settings, and an advisory-locked migration runner.
  84 tests pass. Resolved the §16 database-driver open item: psycopg 3, both modes,
  `prepare_threshold=None`. Migration execution against a live database is still
  pending a `DATABASE_URL`.
- 2026-10-07: Documented the false LSP import warnings in `docs/KNOWN-ISSUES.md`.
  Cause: the pi-lens pyright daemon's cwd is the pyright install directory, so it
  reads no project config and resolves an interpreter without the project's
  dependencies. Fix is a pi restart; not fixable from the repo.
- 2026-10-07: **Step 4 verified against live Postgres.** `.env` switched back to the
  local container (committed default, ec9ac66). Two migration path bugs found and
  fixed: pristine databases had no create path, and the old-shape rename tried
  `DROP INDEX` on a constraint index. Both paths now verified on real databases.
  Step 3's "pending a DATABASE_URL" item is closed.
- 2026-10-07: **Step 5 done.** `backend/app/plugins/sdk.py`: `Item`, `FetchResult`,
  `FetchContext` Protocol, `TypedFailure`, `PluginManifest`, `SDK_VERSION`. 12 tests;
  the ctx member-set test makes the RULE-003 boundary mechanical. Also fixed
  `check_scaffold.py`'s step-4 path (it pointed at a filename that was never
  used; the row stayed red forever).

- 2026-10-07: **Step 6 done.** `manifest.py` (tomllib + closed-field validation,
  hand-rolled sdk range check, structured ManifestErrors) and `host.py`
  (built-ins then PLUGINS_DIR, every failure a SkippedPlugin, import crash
  caught). 20 tests; duplicate-id and import-crash paths verified.

- 2026-10-07: **Step 7 done.** `plugins/rss/` skeleton: manifest + `fetch()` stub
  returning `TypedFailure("unreachable")`. Integration test loads the real repo
  plugin through the host. Steps 5–7 (the second PR's scope) are complete.
- 2026-10-07: **Step 9 done.** `main.py` (healthz/readyz + alembic head check,
  structured JSON logging with request ID + root-level redaction filter) and
  `worker.py` (RUN_WORKER=1 guard, plugin registration, 15s heartbeat beat).
  New `worker_heartbeat` migration. `readyz` verified 200 against live Postgres.
- 2026-10-08: **Step 10 done.** `app/core/auth/`: Argon2id hashing, 256-bit
  session tokens (hash-only storage), idle+absolute expiry, role gate,
  `AuthProvider` Protocol, and the service layer (password change revokes other
  sessions, last-enabled-admin guardrail). Two real bugs caught by the type
  checker: `verify_session` never selected `token_hash` (so every session would
  have failed), and `Result` has no `rowcount`. New `test_database_url` setting
  and a disposable `dailytea_test` database. 157 fast + 24 database tests.
  Also created TASK-0003 (harness governance — see that file).
- 2026-10-08: **Step 11 done.** `app/repositories/`: `BaseRepository`
  (`user_id` required at construction), `NotFoundError` (404), `SessionRepository`,
  and the shared `AppError` base. `app/core/retention.py`: `RETENTION_REGISTRY`
  guarded by a fast migration check and a slow schema check. ADR-0002 proposed.
  Test harness extracted to `backend/tests/support.py` + `conftest.py`; 6
  repository + 2 retention tests. Proven to bite: removing the scope from `get`
  or `revoke` fails the two-user tests.
- 2026-10-08: **Step 12 marked done.** The compose files and Dockerfiles had
  landed earlier (TASK-0003 found this); this session verified the boot
  (`--profile app` up, `/readyz` ok, web 200) and removed the two stale rows
  from `scripts/check_scaffold.py`.
- 2026-10-08: **CI run #4 fix** (TASK-0003): the backend job created
  `dailytea_test` but never ran migrations on it, so 23 slow tests failed on
  `relation "users" does not exist`. New workflow step runs `scripts/migrate.py`
  against `TEST_DATABASE_URL`; locally verified (34 slow tests pass).

## Terminal Status
- **Current state:** Steps 1–11 and 12 complete and verified on `main`.
  `make verify-fast` is green (155 fast tests); the slow suite (34 tests)
  passes against a freshly migrated Postgres 17. TASK-0003 (harness
  governance) is done and ready to move to `harness/tasks/done/`.
- **Next action:** Step 13 — frontend skeleton + OpenAPI drift + CI.
- **Blockers:** none.
- **Open ADR:** ADR-0002 (repository scoping) is **proposed**; a human accepts
  it alongside the code (gated doc trigger for `backend/app/repositories/`).
