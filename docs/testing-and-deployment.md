---
governs: Makefile .github/workflows/ conftest.py scripts/verify_tally.py
verified: 2026-12-23
---

# Testing, deployment, observability

**TL;DR:** `make land-check` gates each PR and `make land-suite` re-earns the receipt; tests use
real Postgres and every body must be able to fail; deployment defaults to a local container;
logs are JSON with request/job IDs, `/healthz`, `/readyz` and an admin operations page.

> Source of truth for: CI gates, test strategy, deployment, observability.

## 1. Testing

- Test evidence without rerunning suites: query the lake (`observe report|digest|brief|affected|sql`) first.
- **Test visibility is a product tool.** `tools/test_visibility/` and `tools/observe` own the observer
  and lake; `pyproject.toml` `[tool.tdt.visibility]` holds `path_roots`, `scan_roots` and
  `data_edges`, and `[tool.tdt.seam_checks]` holds seam commands. Missing or malformed config
  refuses exit 2: the product reader raises `tools/test_visibility/config.py::ConfigError`, and
  the harness seam loader raises `harness/bin/seam_config.py::ConfigError` for an absent file,
  absent table, or invalid TOML. Other harness settings remain in `harness/harness.toml`.

- **Test memory bands: light vs heavy.** Light review selection is `uv run pytest <selected> -m "not slow and not heavy"` under `scripts/memguard.sh <cap> <timeout>`. Price it first with `make cost CMD='pytest <selected>' ARGS='--cap <MB>'`: committed per-file peaks live in `scripts/memory_baseline.jsonl`, a newer local row in `.cache/tdt-visibility/memory.jsonl` (`make cost ... ARGS=--record`) wins, and an unmeasured file stays unknown. Peaks accumulate across files in one process (a 13-file light selection was killed at 1 016 MB under a 900 MB cap), so split when the bound exceeds the cap and never quote the sum as a peak. Tests marked `heavy` — `backend/tests/test_picture_slice.py` (1 332 MB measured after subject inference was serialized in `core/subject_inference.py`, down from a 1 913 MB kill at a 1 200 MB cap), `backend/tests/test_subject_mask_model.py` (910 MB), `backend/tests/test_picture_poster_facts.py` (988 MB) and `backend/tests/test_picture_poster_facts_model.py` (911 MB), and slow `backend/tests/test_curated_every_item_once.py` (a mixed 5-file run hit 2 830 MB and timed out at 300 s; isolated peak not recorded) — run one file at a time under a cap at or above their recorded peak. Acquire `tools/heavy_lock.py` only when starting a heavy run and release it at exit; light tests do not take it and must not wait behind a heavy queue.
- **Real Postgres in tests.** Never SQLite. Never a remote database. The queue,
  `SKIP LOCKED`, `RESTRICT` rules and retention are Postgres semantics. CI uses
  a service container. Locally, use the compose Postgres with a separate test
  database, or testcontainers.
- **Tests never spend the machine's matte models.** The autouse isolation clears ambient
  `MATTE_*` variables, points `MATTE_MODEL_DIR` at an empty directory and restores the product
  tools file; a test that needs a model states its own fake or path.
- **A test body has to be able to fail.** `backend/tests/assertions.py` names
  the forms that count — an `assert` statement, `pytest.raises`, `pytest.warns`,
  `pytest.fail`, a call to an `assert_*` helper — and holds the frozen census of
  the bodies that name none (49 of 4 947 on 13 Dec, every one a validator call
  whose raise is the assertion). A new body that names no form fails its own
  run; a `conftest.py` below `backend/tests/conftest.py` that redefines one of
  its fixtures and an explicit `xfail(strict=False)` fail the gate, in
  `backend/tests/test_the_suite_can_fail.py`.
- **CI gates:** the **landing floor verb** first. On every pull request and push the
  `backend` job runs `make land-check` with its base from `scripts/land_floor.py` — the nine floor
  stages (HEAD-stamp signal, owner tests, parity trio, `check_sizes --changed`, static delta,
  comment pins, pins re-derived, `tip-audit --require-tip`, corpus-quality), one line each.
  On a pull request the base is the PR's own base commit (`github.event.pull_request.base.sha`);
  a stacked PR therefore diffs its own work, not a receipt from its ancestry. On a push it is
  the push `before` sha as the same bounded base: a landed land-suite receipt at or after that
  before sha replaces it, and a stale receipt behind it is ignored (`scripts/land_floor.py`).
  An unknown or non-ancestor before sha refuses exit 2 NOT MEASURED, never a guessed base.
  The same floor is the single local pre-PR/pre-push gate: bare
  `make land-check` resolves the branch base through the claim / upstream merge-base, and
  `BASE=<sha>` overrides it; owner-tests still runs `verify-changed`, so the visibility lake
  records the same selection locally and in CI. `COMPARE_BASE` is the seam
  gate's own expression: the PR base sha for `pull_request`, the push's `before` sha for pushes.
  A new-branch push (`before` = `0000…`) has no parent commit to diff, so the seam gate step
  skips that push with a legible message; the `pull_request` run gates the same diff against its
  PR base, and the harness still refuses the zero sha exit 2 NOT MEASURED if handed one directly.
  Every other missing or unresolvable base fails closed exit 2, never guessed: a force-push's old
  `before` may be absent from a fetch-depth: 0 checkout, which fetches refs and not unreachable
  objects, so it refuses too. On a pull request the `backend` job checks out the
  head commit (`ref: github.event.pull_request.head.sha || github.sha`), not GitHub's merge
  commit, so the floor tests the tree the author committed and the local
  `.cache/land/suite_green.json` receipt stays valid when the base moves; pushes keep
  `github.sha`; `land-suite` re-earns the receipt on the pushed merge candidate. `verify.yml`
  spells no `ruff`/`pyrefly`/`check_sizes`/`tip-audit` step: the floor owns them and
  `harness/tests/test_ci_names_the_size_gate.py` refuses a re-spelled copy. The
  **merge candidate** (push to `land/**`) also runs the `land-suite` job:
  `make land-suite` = the whole Python suite (every pytest root,
  `land_suite_config.SUITE_PATHS`) on a clean tree plus the `.cache/land/suite_green.json` receipt
  whose `scope` names those dirs (floor `8b4a44baa` fresh clone, 4 workers: 718+239+117 s ≈ 18 min pytest;
  job installs Postgres 17 + migrations + `frontend/node_modules` + Chromium) — not a per-PR cost. Then the
  **CI-only** steps the floor does not cover: the whole-tree fast and slow `pytest` suites
  under the visibility observer (against Postgres 17), the fast fault drills D1/D2/D4, the
  seam gate, `uv run lint-imports` (the layering contract — the floor does not run it),
  `svelte-check`, Vitest, a Playwright **smoke subset**, the OpenAPI and client drift
  check (`make docs-drift`), and a **Docker build-and-boot check** (builds the images,
  applies migrations with the explicit migrate profile, starts the stack, asserts
  `/readyz`); `env-matrix` runs `make test-env-stripped`. Both jobs
  that run `scripts/tests` (`backend`'s owner tests and whole-suite fallback, and `land-suite`)
  install ripgrep (`ubuntu-latest` ships none and `scripts/check_search_truth.py` shells `rg`),
  and the `backend` job installs the frontend tree and Chromium before the floor because the
  floor's `verify-changed` fallback runs `make tests-fe`, which launches the `@smoke` Playwright
  subset (and any selected `.e2e.ts`); without the browser PR #129's owner-tests exited 2 on
  `Executable doesn't exist`. `land-suite` installs Chromium before the suite for the same
  reason: `scripts/edition_reel/tests` page shots launch Playwright's Chromium from
  `frontend/node_modules`. `harness/tests/test_verify_jobs_browser.py` holds both installs
  before the floor and the suite; `test_verify_jobs.py` parses the workflow and probes `make`
  with that env. verify.yml sets `MAKEFLAGS: --no-print-directory` so GNU Make 4.3's sub-make banner
  is off in children (it broke `test_first_minute`'s 18-line `make help` cap and
  `test_ops_verdicts`); `scripts/verify_stages.py::stage_env` sets it too after its jobserver
  scrub.
  The `backend` job's `timeout-minutes` is **40**: a diff the import graph cannot attribute
  makes the floor's owner-tests stage fall back to `make verify-fast` (1 364 s measured), over
  the old 20-min (1 200 s) budget alone — worst case ~1 600–2 000 s, so 40 min holds it. The
  floor's own `owner-tests` step cap is **1500 s** (provisional 22 Dec; owner-approved 1200 on
  18 Dec): PR #146 push needs ~1185 s (960 s Python selection measured + ~190 s frontend
  Playwright + 35 s static) and 1200 killed run 51030132804; other floor stages keep 900 s. The `e2e`
  job's `timeout-minutes` is **25** (was 15): run 51030142069 cancelled at 15m16s during apt
  font downloads in `npx playwright install --with-deps chromium` on a slow mirror.
  Additional gates: `harness check --fail-on-seam` (change boundary checks),
  `harness scrub` (personal-identifier scan) and `scripts/check_doc_citations.py` (a
  doc's code pointer names code that is there) in `verify-docs`; in CI only: `pip-audit`
  and `npm audit` (dependency vulnerabilities), `zizmor` (workflow lint), and `gitleaks`
  (secret scan of full history, complementing `scrub`). Nightly only, never on a push:
  `deptry` (declared dependencies vs `backend/app` and `plugins/` imports), the two instrument
  alarms, `make sabotage` (each guard fails when its subject breaks), bare `make flake-test`
  (the flake hunt still measures), and `scripts/tests` under `scripts/known_reds.py` (the
  pre-floor suite CI; nightly schedules `main`, out of scope).
- **The static five, with the exact commands.** Copy-pasteable, flags included:
  `uv run ruff check .`; `uv run ruff format --check .`;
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
- **The frontend gate runs `svelte-kit sync` first.** A direct `npx svelte-check` in a worktree that has never run sync reports every route's `./$types` import as missing (230 errors on 1 Dec): `frontend/.svelte-kit/types/` is generated and untracked. `npm run check` does both (`svelte-kit sync && svelte-check`), as does `make verify-fast`; a script calling `npx svelte-check` directly must run `npx svelte-kit sync` (or `npm run check`) first.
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
  0.8 s, first focused test 3.8 s. A read-only analysis lane may stay in the shared checkout; a
  lane that edits files on purpose may not. `git coworktree --help` prints no man page in 0.1.0
  and the subcommand works, so do not fall back to `git worktree add` and lose the sharing. Run
  `uv sync` in the worktree before the first test: `uv run` there builds its own `.venv`, while
  the main checkout's editable install points at the main tree — a worktree that borrows it
  silently derives 0 routes from `load_app()` and fails four route tests that are not broken.
- **Where the full Playwright suite runs.** The full verification is nightly's, with
  `make verify-full` as its local equivalent. On CI, pushes and PRs run only the cases
  tagged `@smoke` (one flow per surface, ten today) in the `e2e` job of `verify.yml`, for a
  fail-fast signal; `nightly.yml` runs the whole CI-eligible suite on `main` every night, and
  on demand. A nightly failure is a report, not a merge gate.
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
- **A law test owns a fixture; a material test owns an invariant.** A rule test
  (`the fit law refuses a shape taller than its room`) builds material to break the rule, so
  only the rule can turn it green or red. A test running the real style over the real pool
  states what material cannot change (`no ink stands past the foot`, `the job composes`), never
  a reason today's fit emits. Pin the reason in the fixture test, the outcome in the real one.
  Cost on record: `test_curated_compose_plans.py` demanded `fit.shape_refused` kept `main` red
  8–12 December on a paper that had improved; deleted not pinned, the fit law's falsifier is
  the fixture test in `test_curated_shape_layout.py`.
- **Invariant tests.** No unscoped repository query returns another user's rows,
  the retention registry covers every table referencing `item_versions`, and
  editions and item versions are never updated.
- **Fetch-layer security tests.** Cover SSRF through redirects, DNS rebinding,
  oversized responses, and slow-loris timeouts.
- **Schedule and clock tests.** Cover timezones, DST gaps and overlaps, missed runs,
  double ticks, intended-slot edition dates across midnight, grace boundaries,
  retry identity, zone-edit pair policy, malformed-zone unavailability, bounded Home
  counts and production clock-injection refusal (`test_proof3_*.py`). They share one database, so they are exclusive by construction:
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
  database. **The local container is the default**: no developer has to own a
  database, and no workflow depends on which one is in use. Prefer a private
  database for day-to-day work — a shared one makes failures ambiguous (a
  migration collision or another developer's worker claiming a job looks like a
  bug in your change) for the cost of a container.
- **The shared cloud database is a test box, not a development database.** It
  exists only to check a change against a hosted runtime without Docker:
  optional, never required for local verification, disposable.
- **Docker self-hosting:** `compose.yaml` builds the backend and web images and
  starts Postgres, the API, worker and web app under the app profile. Apply
  migrations first as an explicit one-shot operator step:

  ```bash
  docker compose --profile migrate run --rm migrate
  docker compose --profile app up -d --build
  ```

  Follow the [README](../README.md#self-host-with-docker) for the local setup.
  The app profile never starts `migrate`, but still starts its bundled Postgres
  even when database URLs name a remote server.
- **Migrations and readiness:** migrations run explicitly before `api` and
  `worker` start; a Postgres advisory lock guards them. Compose's `migrate`
  service is opt-in through the `migrate` profile, never the app profile. The
  api health check uses `/readyz` (database plus migration head), and `web`
  and `worker` wait for it, so an unmigrated database fails closed instead of
  racing. Cloud setup probes connectivity without migrating. A local development
  reset uses `scripts/reset_dev_db.py`, which refuses ambiguous/non-development
  targets.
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

The web container sets adapter-node `BODY_SIZE_LIMIT=3M` (a 2 MiB avatar needs
room for multipart headers and boundaries), any public reverse proxy must allow
3 MiB request bodies too, and web deployed outside Compose needs the same limit
set explicitly (the default is too small). The profile action still rejects files
over 2 MiB, the API independently enforces `MAX_AVATAR_BYTES` (default 2097152),
and browser conversion's 20 MiB input cap needs no 20 MiB server limit. See
`docs/auth-and-api.md` §1 for accepted formats and account behavior.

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
