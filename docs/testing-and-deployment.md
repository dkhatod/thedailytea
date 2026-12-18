---
governs: Makefile .github/workflows/ conftest.py scripts/verify_tally.py
verified: 2026-12-18
---

# Testing, deployment, observability

**TL;DR:** `make land-check` gates each PR and `make land-suite` re-earns the receipt; tests use
real Postgres and every body must be able to fail; deployment defaults to a local container;
logs are JSON with request/job IDs, `/healthz`, `/readyz` and an admin operations page.

> Source of truth for: CI gates, test strategy, deployment, observability.

## 1. Testing

- Test evidence without rerunning suites: [testing-visibility.md](testing-visibility.md) — query the lake (`observe report|digest|brief|affected|sql`) first.

- **Real Postgres in tests.** Never SQLite. Never a remote database. The queue,
  `SKIP LOCKED`, `RESTRICT` rules and retention are Postgres semantics. CI uses
  a service container. Locally, use the compose Postgres with a separate test
  database, or testcontainers.
- **A test body has to be able to fail.** `backend/tests/assertions.py` names
  the forms that count — an `assert` statement, `pytest.raises`, `pytest.warns`,
  `pytest.fail`, a call to an `assert_*` helper — and holds the frozen census of
  the bodies that name none (49 of 4 947 on 13 Dec, every one a validator call
  whose raise is the assertion). A new body that names no form fails its own
  run; a `conftest.py` below `backend/tests/conftest.py` that redefines one of
  its fixtures and an explicit `xfail(strict=False)` fail the gate, in
  `backend/tests/test_the_suite_can_fail.py`.
- **CI gates:** the **landing floor verb** first. On every pull request and push the
  `backend` job runs `make land-check BASE="$COMPARE_BASE"` — the seven floor stages (the
  HEAD-stamp signal, owner tests by the diff, parity trio, `check_sizes --changed`, static
  delta, pins re-derived, `tip-audit --require-tip`), one line each. `COMPARE_BASE` is the seam gate's own
  expression: the PR base sha for `pull_request`, the push's `before` sha for pushes (a
  new-branch push has `before` = `0000…`, which the floor refuses exit 2 NOT MEASURED,
  never guesses; a force-push's old `before` sha may be absent from a fetch-depth: 0
  checkout, which fetches refs and not unreachable objects, so that push also refuses
  exit 2 until the next push). On a pull request the `backend` job checks out the head commit
  (`ref: github.event.pull_request.head.sha || github.sha`), not GitHub's merge commit, so the
  floor tests the tree the author committed and the committed `evidence/suite_green.json`
  receipt stays valid when the base moves; pushes keep `github.sha` and `land-suite` re-earns
  the receipt on the pushed merge candidate. `verify.yml` no longer spells `ruff`, `pyrefly`, `check_sizes` or
  `tip-audit` in a step of its own: the floor owns them, and
  `harness/tests/test_ci_names_the_size_gate.py` parses the workflow and refuses a
  re-spelled copy. The
  **merge candidate** (push to `land/**`) also runs the `land-suite` job:
  `make land-suite` = the whole Python suite (`scripts/tests backend/tests harness/tests`,
  `land_suite_config.SUITE_PATHS`) on a clean tree plus the `evidence/suite_green.json` receipt
  whose `scope` names those three directories (measured at floor `8b4a44baa` in a fresh clone with
  4 workers: 718 s + 239 s + 117 s ≈ 18 min of pytest; Postgres 17 + migrations and
  `frontend/node_modules` are installed by the job) — not a per-PR cost. Then the
  **CI-only** steps the floor does not cover: the whole-tree fast and slow `pytest` suites
  under the visibility observer (against Postgres 17), the fast fault drills D1/D2/D4, the
  seam gate, `uv run lint-imports` (the layering contract — the floor does not run it),
  `svelte-check`, Vitest, a Playwright **smoke subset**, the OpenAPI and client drift
  check (`make docs-drift`), and a **Docker build-and-boot check** (builds the images,
  starts the stack, asserts `/readyz`); `env-matrix` runs `make test-env-stripped`. Both jobs
  that run `scripts/tests` (`backend`'s owner tests and whole-suite fallback, and `land-suite`)
  install ripgrep (`ubuntu-latest` ships none and `scripts/check_search_truth.py` shells `rg`),
  and the `backend` job installs the frontend tree and Chromium before the floor because the
  floor's `verify-changed` fallback runs `make tests-fe`, which launches the `@smoke` Playwright
  subset (and any selected `.e2e.ts`); without the browser PR #129's owner-tests exited 2 on
  `Executable doesn't exist`. `harness/tests/test_verify_jobs.py` holds both installs before the
  floor. verify.yml sets workflow-level
  `MAKEFLAGS: --no-print-directory` so GNU Make 4.3's sub-make directory banner is off in every
  child (it broke `test_first_minute`'s 18-line `make help` cap and `test_ops_verdicts`), and
  `scripts/verify_stages.py::stage_env` sets the same flag after its jobserver scrub;
  `harness/tests/test_verify_jobs.py` parses the workflow and probes `make` with that env.
  The `backend` job's `timeout-minutes` is **40**: a diff the import graph cannot attribute
  makes the floor's owner-tests stage fall back to `make verify-fast` (1 364 s measured),
  over the old 20-min (1 200 s) budget alone — worst case is ~1 400 s floor + ~25 s other
  floor stages + CI-only steps (~1 600–2 000 s), so 40 min holds it.
  Additional gates: `harness check --fail-on-seam` (change boundary checks),
  `harness scrub` (personal-identifier scan) and `scripts/check_doc_citations.py` (a
  doc's code pointer names code that is there) in `verify-docs`; in CI only: `pip-audit`
  and `npm audit` (dependency vulnerabilities), `zizmor` (workflow lint), and `gitleaks`
  (secret scan of full history, complementing `scrub`). Nightly only, never on a push:
  `deptry` (declared dependencies vs `backend/app` and `plugins/` imports), the two instrument
  alarms, `make sabotage` (each guard fails when its subject breaks), bare `make flake-test`
  (the flake hunt still measures), and `scripts/tests` under `scripts/known_reds.py` (the
  pre-floor suite CI; nightly schedules `main`, out of scope).
- **The static five, with the exact commands.** Each line is copy-pasteable: the gate's own
  commands, flags included. `uv run ruff check .`; `uv run ruff format --check .`;
  `uv run pyrefly check . --project-excludes 'harness-local/**' --project-excludes
  'frontend/scripts/**'` (the excludes are CLI flags because pyrefly 1.3 ignores the
  `pyproject.toml` key, and untracked scratch probes under `harness-local/` are not the
  gate); `uv run lint-imports`; and `uv run python scripts/check_sizes.py`. On the way to a
  fast-forward, `cd backend && uv run python -c "import app.services, app.main"` proves a
  module's import that ruff and the diff cannot.
- **The dead-code ratchet (`scripts/vulture_ratchet.py`).** One script owns the vulture @60 compare
  against `backend/vulture_baseline.txt` (exit 0 green / 1 new findings / 2 NOT MEASURED); the
  nightly `vulture-triage` job and the land path (`make verify-static`, and
  `make verify-static-changed` when the diff touches `backend/app`) call the same script. The
  baseline is data; triage deletes dead code or whitelists a proven false positive
  (`make explain ARGS=ci-vulture-triage`).
- **The tracked context map is compared with the tree by the stage, not by memory.**
  `evidence/context-map.json` is written by `uv run python scripts/context_map.py --write` and
  compared with the tree by `MAP_CHECK` (`context_map.py --check`, 0.21 s warm) in
  `verify-static`, in the shared `SCOPED_STATIC` chain and in `verify-static-changed`'s
  0-changed arm, so a stale map reds the lane's gate before a merge. Measured 18 Dec at
  `08386e4eb`: 25 of 35 `visibility.data_edges` rows were stale and no gate read the file
  (review `worklog-census-decouple-1`). The fix is `--write`, never a hand edit. A new lane
  worklog is a markdown doc the link graph counts, so the commit that adds one also refreshes
  the map (measured 18 Dec: +1 546 B of `orphan_bytes`, the gate reds until `--write`).
- **The frontend gate runs `svelte-kit sync` first.** A direct `npx svelte-check` in a worktree that has never run sync reports every route's `./$types` import as missing (230 errors on 1 Dec), because `frontend/.svelte-kit/types/` is generated and untracked. `npm run check` does both (`svelte-kit sync && svelte-check`), and so does `make verify-fast`; a landing script that calls `npx svelte-check` directly must run `npx svelte-kit sync` (or `npm run check`) before it.
- **A red set is compared by name, not by count.** `uv run python scripts/verify_tally.py
  --diff --changed lane/integration` runs only the test files that reach the modules a branch
  touched (about a minute) and prints `NEW RED` / `FIXED` / `STILL RED` at test-name level
  against the last full run, with each new red's premise; it exits 1 on a new red. `--diff`
  without `--changed` asks the same question of the whole suite. A `--changed` run writes a
  `partial` marker, so it can never become the baseline it is measured against. A run records its
  `mode`: `fast` leaves out the `-m slow` modules, `--slow` measures them too, and a diff between
  modes warns, because a red one never ran is not a red it fixed. A red the
  per-test alarm took (`conftest.py`'s 300 s limit on a machine another lane was rendering on) is
  reported in its own `timeout.under_load` column, never as a failed test: no commit fixes a busy
  machine, so it is unmeasured and the run exits nonzero until the named file is re-run alone.
- **One worktree per writer lane: `git coworktree add`.** It takes the same options as
  `git worktree add`, shares APFS blocks, and places the ignored files `.worktreeinclude` lists
  (`.env`, `frontend/node_modules/`, `harness-local/`). Measured on 13 Dec: spawn 1.5 s, `uv sync`
  0.8 s, first focused test 3.8 s — about six seconds for a tree no other lane can corrupt with a
  half-restored edit, a `ruff --fix`, or an applied mutation. A read-only analysis lane may stay in
  the shared checkout; a lane that edits files on purpose may not. `git coworktree --help` prints
  "No manual entry for git-coworktree" because version 0.1.0 ships no man page: the subcommand
  works, so do not fall back to `git worktree add` and lose the sharing. Run `uv sync` in the
  worktree before the first test: `uv run` there builds its own `.venv`, while the main
  checkout's editable install points at the main tree — a worktree that borrows it silently
  derives 0 routes from `load_app()` and fails four route tests that are not broken.
- **Where the full Playwright suite runs.** Run `make verify-full` on the final
  revision before integration. On CI, pushes and PRs run only the cases tagged
  `@smoke` (one flow per surface, ten today) in the `e2e`
  job of `verify.yml`, for a fail-fast signal; `nightly.yml` runs the whole
  CI-eligible suite on `main` every night, and on demand. A nightly failure is a
  report, not a merge gate.
- **What "CI-eligible" means.** `frontend/playwright.config.ts` names it: its
  `testIgnore` list — reader, gestures, page geometry — measures printed-page
  geometry, which differs between Linux and macOS, so those files stay
  local-only. Everything else runs in CI. The smoke job's cost is `npm ci`,
  Chromium, and the `vite build` its webServer runs, not the ten tests: the
  signal is early, not cheap.
- **Contract tests for every plugin and ranker.** Plugins must return valid
  items or a typed failure, and must touch the network only via `ctx.http`.
  Rankers must give a reason for every item.
- **Composer golden files.** A fixed pool, layout, seen set and clock must
  yield byte-identical editions and decision records.
- **A law test owns a fixture; a material test owns an invariant.** A test for a rule
  (`the fit law refuses a shape taller than its room`) states the rule with material built to
  break it, so only the rule can make it green or red. A test that runs the real style over
  the real pool states something the material cannot change (`no ink stands past the foot`,
  `the job composes`) and never a reason that today's fit happens to emit. Pin the reason in
  the fixture test, the outcome in the real one. Cost is on record:
  `test_curated_compose_plans.py` demanded `fit.shape_refused` for the diptych after two fits
  made the diptych fit, so `main` was red from 8 to 12 December on a paper that had improved.
  That test was deleted rather than pinned: the composition-plans tests were a work in
  progress; the fit law's falsifier is the fixture test in `test_curated_shape_layout.py`.
- **Invariant tests.** No unscoped repository query returns another user's rows.
  The retention registry covers every table that references `item_versions`.
  Editions and item versions are never updated.
- **Fetch-layer security tests.** Cover SSRF through redirects, DNS rebinding,
  oversized responses, and slow-loris timeouts.
- **Schedule tests.** Cover timezones, DST gaps and overlaps, missed runs, and
  double ticks. They share one database, so they are exclusive by construction:
  pytest runs in one process here (no `-n`, no xdist), and each test parks every
  profile that is due before it runs `work_tick`, then restores those slots with
  a compare-and-set (`backend/tests/test_scheduler_db.py`). Running with `-n` or a
  second worker breaks that: `work_tick` has no paper scope.
- **Playwright flows.** Cover onboarding, login, reading an edition, history,
  and print rendering. One flow per surface carries `@smoke` for the PR gate.
- **Plugin fixtures** are recorded responses. A live-network smoke test runs
  separately and cannot block a merge.

## 2. Deployment

- **Development:** `uv` and the Vite dev server run natively. A Postgres is
  needed: `docker compose up postgres`, a local Postgres, or a personal remote
  database. **The local container is the default.** No
  developer is required to own a database, and no workflow depends on which
  database is in use.
- **The shared cloud database is a test box, not a development database.** It
  exists only to check a change against a hosted runtime without Docker; it is
  optional, local verification does not require it, and its contents are
  disposable.
- **Prefer a private database for day-to-day work.** A shared development
  database makes failures ambiguous: a migration collision or a job claimed by
  another developer's worker looks like a bug in your change. A local database
  removes the question for the cost of a container.
- **Docker self-hosting:** `compose.yaml` builds the backend and web images,
  runs migrations, and starts Postgres, the API, worker and web app. Follow the
  [README](../README.md#self-host-with-docker) for the local setup. The app
  profile currently starts its bundled Postgres even when database URLs name a
  remote server.
- **Migrations** run as a one-shot step before `api` and `worker` start. A
  Postgres advisory lock guards them.
- **Postgres version:** pin the major version in CI and compose. A hosted dev
  database may differ from what operators run.
- **Pooled connections (Supabase and similar):** transaction-mode pooling (port
  6543 on Supabase) does not support prepared statements, session-level `SET`
  or advisory locks. Session mode and direct connections behave like ordinary
  Postgres. Therefore **migrations and the worker use `DATABASE_DIRECT_URL`**
  (direct or session mode). It defaults to `DATABASE_URL`. If the API is
  pointed at a transaction pooler, the driver's prepared-statement cache must
  be disabled. The exact setting depends on the driver chosen at plan time.
- **Operator responsibilities.** These are documented, not automated: TLS and
  the public reverse proxy (only `web` is exposed; an example config is
  provided), backups with `pg_dump`, and a separate backup of `SECRETS_KEY`.
  Without `SECRETS_KEY`, stored source secrets are unrecoverable. Every API and
  worker process sharing a database must use the same key. Keep it stable across
  restarts and deployments, and restore the matching key with a database backup.
  Changing the key without re-encrypting stored secrets makes them unreadable.

### Account avatar storage and upload limits

Compose mounts the named `avatar-data` volume at `/var/lib/dailytea/avatars`
in the API container and sets `AVATARS_DIR` to that directory. Native development
defaults to `data/avatars`. Back up avatars separately from Postgres; database
backups do not include these private files. Keep the directory writable by the
API user and do not expose it through the public reverse proxy. Container
recreation preserves the named volume; `docker compose down -v` deletes it.
Multiple API replicas must share this storage to return consistent avatars.

The web container sets adapter-node `BODY_SIZE_LIMIT=3M`: a 2 MiB avatar file
needs extra room for multipart headers and boundaries. The profile action still
rejects files over 2 MiB; the API independently enforces `MAX_AVATAR_BYTES`
(default 2097152). Configure any public reverse proxy to allow at least 3 MiB
request bodies too. Browser conversion happens before submission; its 20 MiB
input cap does not require a 20 MiB server limit. If deploying web outside
Compose, set the same adapter-node limit explicitly (its default is too small).
See `docs/auth-and-api.md` §1 for accepted formats and account behavior.

## 3. Observability

- Structured JSON logs with a request or job ID on every line. Secrets and item
  content are never logged.
- `/healthz` (liveness) and `/readyz` (database and migration state). The worker
  writes a heartbeat row.
- The admin operations page reads existing tables (`jobs`, `source_runs`,
  `plugins`, `worker_heartbeat`): queue depth, stuck jobs, failing sources,
  plugin and model load status.
- Compose jobs emit structured `job_id`, `job_kind`, `stage`, `outcome`, and
  elapsed `duration_ms` fields. A failure also carries the exception type and
  stack locations and, for database errors, a SQLSTATE code, without the
  exception message, source lines, or local values.
  Search the worker logs by job ID. A `refresh` failure happened before
  composition; `compose` covers planning and persistence. The job record keeps
  the stable `compose_failed` code, not the exception details.
- An authenticated reader can call `GET /v1/jobs/failures?limit=20` for up to
  100 recent failed or dead compose jobs on their own papers. This endpoint does
  not expose diagnostic stack details and is not an alerting system.
- Old logs cannot recover exception details the formatter did not record.
  Logs do not notify operators; connect stdout to a monitoring system if alerts
  or log retention are required.
- Prometheus metrics and error-reporting hooks are post-MVP.
