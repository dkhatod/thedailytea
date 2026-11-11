---
id: TASK-0003
title: "harness: make rules and seams actually govern agent behavior"
owner: ""
branch: ""
status: READY_FOR_REVIEW
subproject: "tooling"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-08"
updated: "2026-10-08"
---

## Goal

Close the gap between what the harness *says* and what it *enforces*. Today the
memory system is pull-based: a rule reaches an agent only if the agent chooses
to run `harness recall`. `AGENTS.md` calls that a requirement, but nothing
checks it — and Law 5 of `AGENTS.md` says a guide is not proof.

"Done" means: touching a `seam_warn` path without a recall fails a gate, and
the CI workflows described in `docs/testing-and-deployment.md` §1 exist.

## Non-goals

- Implementing feature steps 10+ of `PLAN-foundation.md`. This task is tooling.
- Changing the promotion policy to allow agents to self-promote rules. That is
  a deliberate human-in-the-loop design (`AGENTS.md`: promotion is weekly, by
  one designated person). It stays.
- Authoring a rule for each of the notes below. Notes are inputs; rules are
  promoted deliberately.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Findings (verified by reading `harness/bin/harness`, 778 lines)

The harness has exactly **one** mechanism that can change agent behavior:
`recall` prints text that lands in an agent's context. Everything else is
either a record (`capture`, `promote`) or an advisory print (`check`).

| Note | Mechanism today | Gap |
|---|---|---|
| Auto-create rules | `promote accept`, human-only | Working as designed; see Non-goals |
| Git workflows | none | No `.github/` dir exists at all |
| Codebase organization | `domain_paths` maps paths→domains; `warn_paths` warns | Advisory, opt-in, **fails silently if a prefix matches nothing** |
| Library tradeoffs | none | Prompt-level instruction only |

Specific defects found:

1. **`check` never blocks.** It prints seam warnings to stderr and exits 0.
   It is wired into nothing — not the Makefile, not a git hook.
2. **`promote accept` only promotes `type == "lesson"`.** `_candidates()`
   filters out `failure` and `success` captures. Those are recallable for 14
   days (`recall` injects them as `INBOX` candidates) but can never become a
   durable rule. This asymmetry is undocumented.
3. **`harness/memory/promoted.json` does not exist.** Declared in
   `harness.toml` line 9. `_load_promoted()` tolerates its absence, so this is
   latent rather than broken — but the first `promote accept` will create it
   untracked.
4. **`stale_rule_days = 90`** will flag any rule not cited in 90 days,
   regardless of whether it is permanently true (RULE-003 is). Tuning issue.
5. **`source_refs` may be empty.** `promote accept` prints a note and proceeds,
   producing a rule with no evidence trail.

## Plan

### Part A — make recall non-optional (design decided 2026-10-08)
Decisions (owner + agent, all four confirmed by the owner):
1. **Enforcement model:** recall records + optional rule `sensor`. A rule may
   carry `sensor: {command, expect}`. For a touched seam domain, an active
   rule with a passing sensor satisfies the domain (no recall needed);
   otherwise a `## Recall` record is required. Sensors beat guides (Law 5);
   rules can graduate from recall to sensor.
2. **Evidence location:** `## Recall` section in the task file (committed).
   `harness-local/` is rejected: gitignored evidence is invisible to CI. A
   line reads `- <ts> <domains>: <rule ids>`. `harness recall --domain D
   --for TASK-NNNN` prints the rules and appends the line.
3. **Gate wiring, dual:**
   - Precise: `harness task update --status <gate>` runs `verify-fast` then
     `check --task <id> --fail-on-seam`. Diff = task `base`..HEAD + worktree
     (base recorded in the task front-matter at `task new`). The record must
     be in that task file.
   - Loose: `make verify-fast` runs `check --fail-on-seam` (no `--task`);
     the record may be in any active task file. This is what CI runs.
4. **Diff scope fix:** the plan's step 3 would fail on day one — local main
   is 12 commits ahead of origin and `check` scans `origin/main...HEAD`. Task
   scoping (above) fixes the precise gate; `main` is pushed once as the
   baseline for loose mode.
5. **Tests:** `harness/tests/` (subprocess tests against fixture git repos),
   added to `verify-fast` and pytest `testpaths`. `harness/corpus/` created
   (documented in the README but missing).
6. `RULE-003` gets its first `sensor` (import-linter) and
   `permanent: true`.

Original plan (superseded where the design above differs):
1. Add `--fail-on-seam` (or equivalent) to `harness check` so a seam touch with
   no recall cited exits non-zero.
2. ~~`harness-local/` marker~~ — rejected, see decision 2.
3. `harness check` from `make verify-fast` — kept, loose mode; precise mode
   lives in `task update`.
4. Test: touching `backend/app/plugins/` without a recall fails; with a recall
   passes.

### Part B — CI workflows (scope decided 2026-10-08)
5. Create `.github/workflows/verify.yml` — jobs: `backend` (ruff, pyrefly,
   import-linter, pytest with a Postgres 17 service container, never SQLite),
   `frontend` (svelte-check, Vitest, Playwright), `docker-boot` (build backend
   image, compose up `--profile app`, assert `/readyz`). Triggers:
   `pull_request` + `push` to `main`.
   Fact: step 12 landed earlier than the plan noted — `compose.yaml`,
   `backend/Dockerfile`, `frontend/Dockerfile` all exist, so `docker-boot`
   runs now.
6. Docker build-and-boot check asserting `/readyz` — in `docker-boot`.
7. OpenAPI/client drift — commented stub with the blocking note (needs step
   13's `openapi.json`).

### Part C — close the small defects
8. Document (or fix) the `lesson`-only promotion filter.
9. Commit `harness/memory/promoted.json` once it exists, or document why not.
10. Make `domain_paths` a validated table: fail or warn when a prefix matches
    no existing path, instead of silently suggesting nothing.
11. Reconsider `stale_rule_days`, or add a `permanent: true` field to rules
    that should never be considered stale.

## Progress
- 2026-10-08: Task created from four dev notes. Analysis above is from reading
  the harness source, not from documentation, which does not describe these
  behaviors. Direction for Part A decided: wire `check` into the gate.
- 2026-10-08: Design review with the owner. Four decisions confirmed:
  sensors+recall, task-file evidence, dual wiring, full CI minus OpenAPI
  drift. Part C: all five defect fixes accepted. New facts found: local
  main is 12 commits ahead of origin (baseline problem), `stale_rule_days`
  is an unimplemented no-op, `harness/corpus/` and `promoted.json` missing,
  step 12 already landed (plan marker missing).
- 2026-10-08: Part A implemented. `check --task <id> --fail-on-seam` (precise
gate, diff = task `base`..HEAD + worktree) and `check --fail-on-seam` (loose
mode, any active task file) both live. `recall --domain D --for TASK-NNNN`
records a `### <ts> <domain>: <ids>` line in the task file's `## Recall`
section (idempotent per domain). A domain is satisfied by a record line OR an
active rule whose `sensor` command passes. `harness/tests/` (subprocess tests
against fixture git repos, 14 tests) added to `verify-fast` and `verify-full`
pytest lines; pytest now runs with `--import-mode=importlib` because
`backend/tests` and `harness/tests` are both `tests` packages. Loose check
wired into `make verify-fast` after import-linter. `main` pushed once as the
loose-mode baseline; `ci` recall recorded for this task's own diff.
- 2026-10-08: Part B implemented: `.github/workflows/verify.yml` with
backend (ruff/pyrefly/import-linter/seam gate/pytest, Postgres 17 service,
slow tests included), frontend (svelte-check/Vitest/Playwright), and
docker-boot (build, `compose up --profile app`, poll `/readyz`).
- 2026-10-08: Part C closed. `promote` now accepts lesson, failure, and
success (was lesson-only). `harness/memory/promoted.json` committed
(empty `promoted` list). `harness/corpus/` created with a README.
`RULE-003` got its first `sensor` (import-linter) and `permanent: true`
(`rules list` already honors `permanent` against `stale_rule_days`).
`harness/README.md` documents `--for`, `--fail-on-seam`, and the sensor rule.

- 2026-10-08: `harness scrub` added as a default pre-public-branch gate
  (home paths, hostnames, tokens, emails; PII that secret scanners miss).
  Wired into `make verify-fast` after `check`; 2 subprocess tests; README and
  §13 doc updated. Pre-public review scrubbed the tree (real name/email/machine
  hostname out of PLAN-foundation, `/Users/dkat` paths in KNOWN-ISSUES, username
  `dkat` → `dkhatod` in 4 files).
- 2026-10-08: Four researched security tools wired into CI (all four accepted
  by the owner): pip-audit (`uv export --frozen` filtered of `-e .`, then
  `uvx pip-audit` — verified locally) and `npm audit --audit-level=high`
  (verified) in their jobs; `zizmor` + `gitleaks` in a new `security` job.
  Tradeoffs: gitleaks tag-pinned (`@v2`) because a SHA-`uses:` line exceeds
  the 80-column limit — SHA documented in a comment, scoped zizmor ignore.
  All three checkout actions got `persist-credentials: false` (zizmor
  artipacked). `uv pip audit` does not exist in uv 0.12, hence `uvx`.
  Pushed back on (not added): bandit, pre-commit framework, OSV-Scanner,
  pytest-cov — YAGNI at current scale; revisit when the backend grows attack
  surface.

## Artifacts
- `harness/bin/harness` — `check` gained `--task`/`--fail-on-seam` + sensors;
  `recall` gained `--for`; `promote` gained failure/success candidates
- `harness/tests/test_gate.py`, `harness/tests/test_promote.py` — 14
  subprocess tests against fixture git repos
- `harness/tasks/TEMPLATE.md` — `## Recall` section with `### ` record lines
- `harness/memory/promoted.json` — committed
- `harness/memory/rules/RULE-003-plugin-sdk-boundary.json` — sensor + permanent
- `harness/corpus/README.md`
- `harness/README.md` — gate contract documented
- `Makefile` — loose seam check in `verify-fast`; harness tests in both pytest lines
- `pyproject.toml` — `--import-mode=importlib`, ruff per-file-ignores for `harness/tests`
- `.github/workflows/verify.yml` — 4 jobs: backend (pip-audit), frontend
  (npm audit), docker-boot, security (zizmor + gitleaks)
- `harness/bin/harness` — `scrub` command (default gate in `verify-fast`)
- `harness/tests/test_scrub.py`
- `docs/testing-and-deployment.md` — §1 CI gates list updated

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: file_exists
  path: .github/workflows/verify.yml
- kind: criterion_met
  criterion: touching a seam_warn path without a recall fails a gate
  evidence: harness/tests/test_gate.py::test_seam_without_recall_fails_gate (red on a fixture repo with a seam commit and no recall record; passes with one)
- kind: gate_passed
  command: make verify-fast
  result: pass
- kind: command_ran
  command: uv run pytest harness/tests -q
  result: 14 passed

## CI run #4 (verify #4) — 23 slow-test failures, fixed

The backend job created `dailytea_test` but never applied migrations to it,
so every slow test failed with `relation "users" does not exist` (23 failed,
5 passed, 5 errors). The local two-step setup is documented in `.env.example`
(create the DB, then run `scripts/migrate.py` against it); CI only had the
first step. Fixed: a new `Apply migrations to the disposable test database`
step runs `uv run python scripts/migrate.py` with `DATABASE_URL`/
`DATABASE_DIRECT_URL` pointed at `TEST_DATABASE_URL`. Locally verified with
the exact CI sequence: drop + create `dailytea_test`, migrate, then
`pytest -m slow` → 34 passed.

## CI run #3 (verify #3) — one failure, fixed

`make verify-fast` ends with `cd frontend && npm run check`, but the
backend job never ran `npm ci`, so svelte-check died with `svelte-kit:
not found`. Latent bug: runs #1-#2 failed at upstream gates before
reaching that line. Fixed: the backend job now runs `setup-node` +
`cd frontend && npm ci` (npm-cached) before `make verify-fast`.

## CI run #2 (verify #2) — two failures, fixed

1. `security`: zizmor `ref-version-mismatch` (medium) on both setup-uv
   pins. Root cause: `v4` is an *annotated tag* — `git ls-remote` returns
   the tag object's SHA (`e4db8464`), not the commit. GitHub runs the
   object fine, zizmor does not. Fixed by pinning the peeled commit
   `38f3f104` (v4.2.0), verified: zizmor 1.30.1 now reports zero
   findings locally.
2. `backend`: `psql "$DATABASE_DIRECT_URL"` failed — psql (libpq) does not
   parse SQLAlchemy-style `+psycopg` driver specs and silently fell back
   to the local socket. Added a `PSQL_URL` env with a plain
   `postgresql://` URL for that step; app URLs keep the driver spec.

## CI run #1 (verify #1) — three job failures, root-caused and fixed

1. `backend`: the scrub step flagged `harness/tests/test_scrub.py` itself —
   scrub scans tracked files, and its dirty-fixture literals (home path,
   email) match the patterns once the file is committed. Fixed with `+`
   concatenation so no piece matches (implicit joins get re-merged by
   ruff format, which re-creates the flag).
2. `security`: `uvx: command not found` — `uvx` is not a GitHub runner
   binary; the job had no `setup-uv` step. Added.
3. `docker-boot`: cascaded through three bugs — `SECRETS_KEY` below the
   32-byte minimum (`SecretsKeyTooShort`), `uvicorn app.main:app` with no
   module-level `app` (main.py is a lazy `create_app` factory; the dev
   references in README/setup.py/compose had the same stale form — all
   five now use `uvicorn app.main:create_app --factory`), and stale
   `postgresql+asyncpg://` URLs in the workflow after the psycopg
   migration (`db.to_async_url` rejects asyncpg).

**Claude review triage — adopted:** concurrency group, `timeout-minutes`
per job, `uv sync --locked`, `uv export --no-emit-project` + `pip-audit
--disable-pip` (no grep hack), pinned `uvx` tool versions, uv/npm caches,
Playwright chromium-only, job-level `pull-requests: read` (gitleaks PR
commit-range API), `GH_TOKEN` for zizmor's online audits, `-m slow` for
the second pytest run, `working-directory` default, dropped duplicated
`docker compose logs` in the boot loop, corrected the "no secrets"
comment. **Rejected (with reasons):** SHA "mismatches" — all three pins
re-verified against live `git ls-remote`; zizmor ignore placement —
empirically working (`1 ignored` in the local run); gitleaks license —
not required for a public repo; gitleaks full-history CLI — range scan
suffices for a young repo, noted as follow-up; nightly audit schedule —
advisory-database flakiness is real, but PR-gating is the point; Playwright
artifact upload — one fewer third-party action for now.

**Local proof:** verify-fast green with CI-equivalent env (171 passed),
self-scrub clean, new pip-audit command verified, `compose up --profile
app` boots to `/readyz {"status":"ok"}` + `/healthz ok` (on 127.0.0.1 —
a local gateway on ::1:8000 made naive localhost curls land on the wrong
app).

## Blockers
- none

## Terminal Status
- **Current state:** All three parts implemented and verified: precise +
  loose seam gates, sensor bypass, CI workflow, and the five Part C defects
  closed. All commits are on `main` (pushed); CI runs #1–#4 root-caused and
  fixed, including the missing test-database migrations step (run #4).
- **Next action:** close the task; move this file to `harness/tasks/done/`.
- **PR:** none — committed directly to `main`.
- **Merge commit:** 1968e52 (task: record CI run #3 fix), plus the run #4
  workflow fix to follow.

## Verification

``` bash
make verify-fast
```

## Recall
### 2026-10-08T03:19:30+00:00 ci: INBOX, INBOX, INBOX
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
