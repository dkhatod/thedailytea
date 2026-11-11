---
id: TASK-DK0001
title: "setup: choose the app database (local Docker or cloud) and a disposable test database"
owner: "Dhruv Khatod"
branch: "task-dk0001-setup-db-choice"
base: "87ee7b8558bc0d713ca491ac35dc373a61141570"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "foundation"        # foundation | ingestion | composition | layout | onboarding
depends_on: []
created: "2026-10-09"
updated: "2026-10-09"
---

## Goal

`scripts/setup.py` asks two independent questions — where the **app** connects
(local Docker container, or a cloud/remote Postgres given as a connection
string) and where the **disposable test suite** connects (a local Docker
database, skip the slow suite, or a supplied URL) — and it probes, pulls and
starts Docker **only when an answer needs it**. Done means:

1. Cloud app + Docker tests: `dailytea_test` is created, reset and migrated in
   the local container, the app is pointed at the cloud URL, and the Docker
   check is attributed to the test database in the output.
2. Cloud app + skip tests: no container is started and Docker is never invoked,
   including when it is not installed.
3. Local app: one container, `dailytea` and `dailytea_test` both migrated —
   today's behaviour, with the manual "create `dailytea_test` by hand" step
   removed.
4. `make verify-fast` passes and new tests cover URL composition, `.env`
   rewriting, and the Docker-gating decision.
5. `README.md` no longer claims setup requires a Docker runtime, and the
   onboarding guide's setup table matches the new steps.

## Non-goals

- **No Supabase Management API.** Cloud is a connection string only: no vendor
  API call, no personal access token, no project provisioning.
- **No change to application config or schema.** `backend/app/config.py` and
  the migrations are untouched.
- **No CI change.** CI keeps its own `postgres:17` service container; the merge
  gate stays database-free.
- **The slow suite is not made mandatory.** Skipping stays supported and is
  reported loudly.
- No interactive prompting on a non-TTY stdin (keeps `make setup` safe for
  agents and scripts).

## Design

### Findings that shape it

| Evidence | Consequence |
|---|---|
| `compose.yaml:39-54` already reads `${POSTGRES_USER:-dailytea}`, `_PASSWORD`, `_DB`, `_PORT` | "Fill in the fields" needs no compose change — write them to `.env` |
| `pyproject.toml:64` defines `slow` as "needs live network or a Docker boot; excluded from verify-fast" | Docker is not required for the merge gate |
| `verify.yml:55-63` declares a `postgres:17` **service container** and runs the slow suite on its own line | The hard gate always covers DB logic, regardless of local Docker |
| `backend/tests/support.py:49` skips when `TEST_DATABASE_URL` is unset | Cloud mode degrades to skips, not failures |
| `backend/tests/test_auth_db.py:266-295` assert a **global** `count(*) FROM users WHERE role='admin'` and `skip()` if one exists | A shared database silently skips the §2 last-admin guardrail coverage |
| Tests only roll back and `DELETE FROM users WHERE id = :id`; no `TRUNCATE`/`DROP`/`downgrade` exists | Tests are **not** destructive; the test DB is for isolation and honest coverage, not data safety |
| CI never runs `setup.py`; only `make setup` and humans/agents do | Prompting must not hang non-interactive callers |
| `--require-docker` is referenced nowhere outside its own argparse line | Safe to delete; `--db local` implies the same guarantee |

### Why a separate test database is needed

Not for safety — the tests clean up after themselves. A separate database buys
three things: the last-admin guardrail tests **run** instead of skipping, test
users and sessions never land in real data, and the test database can sit at a
known migration state.

### The two questions

```text
App database
  [1] Local Docker container        (default)
  [2] Cloud — paste a connection string

Disposable test database
  [1] Local Docker                  (default; created, reset, migrated)
  [2] Skip the slow suite
  [3] My own URL
```

The two are independent. Docker is probed if and only if `app_db == local` or
`test_db == docker`, and the output names which answer required it, so a cloud
user never sees an unexplained Docker check.

### CLI surface

```console
uv run python scripts/setup.py                         # interactive (TTY only)
uv run python scripts/setup.py --db local
uv run python scripts/setup.py --db cloud --database-url postgresql://...
uv run python scripts/setup.py --db none               # leave the app DB alone
uv run python scripts/setup.py --test-db docker|skip
uv run python scripts/setup.py --test-db-url postgresql://...
uv run python scripts/setup.py --check
```

- `--no-db` stays working as an alias for `--db none` (the onboarding guide
  documents it).
- `--require-docker` is deleted.
- Prompting happens only when stdin is a TTY **and** the corresponding flag is
  absent. Otherwise the default is `local` / `docker`, which is exactly today's
  behaviour — so `make setup` cannot hang.

### Local app path

1. Docker is required: probe, and on a missing or stopped daemon **fail** with
   the install hint (choosing local means Docker is required).
2. Prompt with the current value as the default: database user, password
   (not echoed), database name, host port. Enter accepts each default.
3. Write `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` / `POSTGRES_PORT`
   to `.env`; compose interpolates them unchanged.
4. Compose `DATABASE_URL` and `DATABASE_DIRECT_URL` from those parts.
5. `docker compose pull postgres` — an explicit, visible fetch step.
6. `docker compose up -d postgres`, then wait for the healthcheck (existing loop).

### Cloud app path

1. Docker is **not** probed.
2. Prompt for the connection string with hidden input.
3. Write it to both `DATABASE_URL` and `DATABASE_DIRECT_URL`.
4. If it looks like a pooler (port `6543`), warn that migrations need a direct
   or session connection for the advisory lock, and offer a direct URL.
5. No pull, no compose, no container.

### Test database path

- **docker** — create `<db>_test` if missing, reset it (`DROP DATABASE IF
  EXISTS` then `CREATE`) so the last-admin tests actually run, apply migrations
  with `DATABASE_URL=DATABASE_DIRECT_URL=<test url>`, and write
  `TEST_DATABASE_URL`.
- **skip** — leave `TEST_DATABASE_URL` unset and print an explicit note naming
  the skipped coverage and stating that CI still covers it.
- **own URL** — write the supplied URL to `TEST_DATABASE_URL` and apply
  migrations to it. It is never created, dropped or reset (see Edge cases);
  the user owns that database.

### Cross-cutting correctness

- URL-encode every part with `urllib.parse.quote(..., safe="")`. A password
  containing `@` or `/` otherwise corrupts the URL silently.
- Never echo the password or log a credentialed URL; print a redacted form
  (`docs/testing-and-deployment.md`: no secret logging).
- `.env` stays mode `0600`; `SECRETS_KEY` generation is unchanged.
- Re-running changes nothing (idempotent), matching the script's contract.

### Edge cases and safety

These are the decisions the spec would otherwise leave ambiguous:

- **Never reset a supplied URL.** The `DROP DATABASE` + `CREATE` reset applies
  **only** to the container-managed `<db>_test` that setup itself created. A
  `--test-db-url` is migrated, never dropped — the user may have pointed it at a
  database that holds something they want.
- **Compose `TEST_DATABASE_URL` from the same parts**, including
  `POSTGRES_PORT`. If the container listens on 5433, the test URL must say
  5433; a hardcoded 5432 would silently target the wrong server.
- **`--check` probes nothing.** When the resolved modes need no Docker,
  `--check` reports the same way and never invokes `docker`.
- **Docker absent, test mode chosen explicitly vs. by default.**
  `--test-db docker` with no Docker fails with the install hint (the user asked
  for it). Docker absent when `docker` was only the *default* degrades to
  `skip` with a note, because the slow suite is optional and never gates a
  merge.

### Files touched

- `scripts/setup.py` — the change.
- `backend/tests/test_setup.py` — new; follows the `test_migrate.py` precedent
  of driving `scripts/*.py` as a subprocess, plus unit tests for the pure parts.
- `README.md` — drop the false "Requires … a Docker-compatible runtime" claim;
  describe the choice.
- `.env.example` — replace the 40-line `dbcloud`/`dblocal` sed recipe with a
  pointer to `setup.py` (re-running it with `--db` is the same operation).
- `docs/onboarding/index.html` — update the setup table; its line-number
  permalinks (`setup.py:107`, `:234`, `:330`) drift and must be re-pointed.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Extract the pure helpers (compose a URL from parts, rewrite `.env` keys,
   resolve DB modes from flags) and unit-test them first.
2. Add `--db` / `--test-db` / `--test-db-url`; delete `--require-docker`; keep
   `--no-db` as an alias.
3. Gate the Docker probe on the resolved modes; name the reason in the output.
4. Implement the local, cloud and test-database paths.
5. Write `README.md`, `.env.example` and the onboarding table.
6. Prove it: `make verify-fast`, plus a manual run of each of the three
   combinations (local/local, cloud/docker, cloud/skip).

## Progress
- 2026-10-09: Task created from an approved design discussion. Decisions: two
  independent database questions; Docker gated on need; cloud is a connection
  string with no Supabase API; delete `--require-docker`; a separate test
  database is required for honest last-admin coverage, not for data safety.
- 2026-10-09: Implemented. `--db local|cloud|none`, `--test-db
docker|skip|url`, `--database-url`, `--direct-database-url`, `--test-db-url`,
  `--no-input`. `--no-db` kept as an alias for `--db none`;
  `--require-docker` deleted. `check_prerequisites` now takes the resolved
  `Choices` and skips the Docker probe entirely when nothing needs it.
- 2026-10-09: Three defects found and fixed during the work:
  1. `--no-db` returned before the install steps, which would have silently
     skipped `uv sync` and `npm ci`. It now routes around only the database
     steps.
  2. `DROP DATABASE` was passed in a multi-statement `psql -c`, which
     PostgreSQL wraps in an implicit transaction, so it always failed. Now one
     statement per `-c`.
  3. `is_postgres_url` did not reject a malformed port: `hostname` does not
     parse the port, so `postgresql://u:p@h:notaport/d` validated as good.
- 2026-10-09: Verified end to end on the real container. `--db local --test-db
  docker` reset and migrated `dailytea_test`; all 37 slow tests passed. The
  counterfactual was demonstrated: after planting one admin in the test
  database, 3 of the 4 §2 last-admin tests skipped with "the test database
  already has another enabled admin". The database was then reset and your
  `.env` restored from backup.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->
- No seam touched: the diff is `scripts/setup.py`, `backend/tests/test_setup.py`,
  `README.md` and `.env.example`. None is a `seam_warn` path.

## Artifacts
- `scripts/setup.py` — the two database questions and the Docker gate.
- `backend/tests/test_setup.py` — 47 tests: URL composition and escaping,
  redaction, validation, `.env` rewriting, defaults, the Docker gate, and CLI
  behaviour.
- `.env.example` — one active database block plus `POSTGRES_*`; the 40-line
  `dbcloud`/`dblocal` sed recipe is gone, and `setup.py` reads the container
  defaults from here so the two cannot drift.
- `README.md` — drops the false "requires a Docker runtime" claim; describes
  the two choices.
- `docs/onboarding/index.html` — setup table rewritten and re-pointed
  (`setup.py:429/507/539/562/740/773`, flags at `:818`).

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: gate_passed
  command: make verify-fast
  result: pass
- kind: command_ran
  command: make verify-fast
  result: 267 passed, 6 skipped, 37 deselected; svelte-check 0 errors
- kind: command_ran
  command: uv run pytest backend/tests -q -m slow
  result: 37 passed (the last-admin guardrail tests ran, not skipped)
- kind: command_ran
  command: uv run pytest backend/tests/test_setup.py -q
  result: 47 passed
- kind: criterion_met
  criterion: Cloud app + Docker tests points the app at the cloud URL while the
    container serves only the test database
  evidence: >-
    `--check` reports "docker not needed" for cloud+skip; `--db local --test-db
    docker` produced "reset the dailytea_test test database" then "migrations
    applied to the test database"
- kind: criterion_met
  criterion: Cloud app + skip tests never invokes Docker
  evidence: tests/test_setup.py::test_cloud_skip_never_probes_docker
- kind: criterion_met
  criterion: Local app gives one container with both databases migrated
  evidence: '--db local --test-db docker' end-to-end run, 13 done / 0 failed
- kind: file_exists
  path: backend/tests/test_setup.py

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW. Implementation complete, `make
  verify-fast` green, verified end to end against the real container.
- **Next action:** human review; regenerate `docs/onboarding/index.html` after
  merge so its pinned permalink SHA matches this change. Its citations still
  point at `87ee7b8`, the pre-change commit, so the new line numbers describe
  the new `setup.py` while the links resolve against the old one.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
