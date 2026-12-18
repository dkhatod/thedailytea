# Development setup

**TL;DR:** `make setup` installs uv, Node 26+ and the pinned Python, asks where the app and the
test suite connect, writes `.env` and verifies the install by running the test suite and the
architecture contracts. Development defaults to a local Postgres container, one worker per
database; the Anti-patterns list is the short version of the non-negotiables.

For the project overview and self-hosting status, see the [README](../README.md).

## Setup

No prerequisites: `make setup` installs [uv](https://docs.astral.sh/uv/) and
Node.js 26+ if you do not already have them, then does the full setup. A
Docker-compatible runtime (Docker Desktop, OrbStack, Colima, or Podman) is
needed **only** if you choose a local container. The script says which answer
required it, and never inspects Docker when your answers do not need it.

```bash
python3 scripts/fetch_core_models.py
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

The API and worker record local telemetry by default (job spans, HTTP request
spans, resource samples) in the private `harness-local/performance/` directory,
which `observe ingest` reads. Set `TDT_TELEMETRY_DIR` to use another private
directory, `TDT_TELEMETRY_KINDS` (`jobs,http,resources`) to narrow what is
written, or `TDT_TELEMETRY=false` (or an empty directory) to disable recording.
`make dev-api` / `make dev-worker` pass the environment through unchanged.

Open <http://127.0.0.1:5173>.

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
DATABASE_URL=postgresql://dailytea:dailytea@127.0.0.1:5432/dailytea_test \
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
| `make verify-docs` | Harness checks and tests for docs-only changes |
| `make verify-static` | Static checks only (ruff, format, pyrefly, the vulture @60 baseline ratchet, file sizes) in seconds; run before committing |
| `make verify-static-changed` | The same checks scoped to the python files this branch changed — committed or not — for lanes (`FILES="a.py b.py"` scopes it by hand), plus the same @60 ratchet when the diff touches `backend/app`; the PR gate keeps the repo-wide form. The base is `BASE=<ref>` when you pass it, else the commit this checkout's claim recorded, else the merge base with main, and the run prints which: `BASE=HEAD` is the uncommitted-edits-only form. Nothing selected says so and runs the doc sweeps; a base that cannot be resolved exits `2`. When the diff can break an import contract — a changed `.py` in a package holding a module `pyproject.toml`'s `[tool.importlinter]` names (`backend/app/**` here, so transitive chains through non-contracted modules are selected), or `pyproject.toml` itself — it also runs `uv run lint-imports` and reds only on a break `BASE` does not already have; the 0-python form still calls that row, so a `pyproject.toml`-only edit is checked, a docs-only diff prints it skipped, and the tree's pre-existing breaks are stated, never fatal (at floor `08386e4eb`: `The curated engine imports no app layer`, `The curated editor imports facts and contracts only`, `The curated flow pours with the typesetter only`) |
| `make verify-contracts` | The import-contract row alone, for the base `BASE=<ref>` resolves to: `uv run lint-imports` here and in a throwaway worktree of the base, red only on a signature this diff introduces; a signature is `<contract>|<forbidden module from the full chain>` after ANSI escapes and the `(N ignored imports)` verdict suffix are stripped, so lint-imports' varying representative chain does not flip the gate |
| `make check-sizes-changed` | Sizes for the files you changed only (uncommitted and untracked against `HEAD`; `BASE=origin/main` adds branch commits), green while the tree's other files are red. With no `BASE` and nothing uncommitted it refuses and exits `2`: it measured nothing, so there is no verdict to read |
| `make check-sizes-delta BASE=origin/main` | The same answer as a table, one row per changed file: `now N  budget B  ceiling 700  (grown by D since BASE)`. Exit `0` at or under budget, `1` over budget (or a code file outside every scope), `2` nothing to compare — and a file already over its budget at BASE and not grown reads `debt, unchanged`, not this branch's red |
| `make verify-static-delta BASE=origin/main` | Attribution: the four static checks at base vs here; fails only on failures this tree introduces |
| `make upkeep` | The maintainability ranking, one page in about two seconds: per module its **headroom** (`lines/ceiling`, the ceiling because `scripts/size_budgets.json` records a file at the size it already is — 1 387 of 1 526 modules had budget == lines when this landed, so the ratchet is printed as `*` and is not a denominator), **churn** (commits in a 90-day `git log`), **fan-in** (importers in `scripts/concepts.py`'s graph), **owners** (who touched it ≥3× in the window), **test contact** and a **forecast**. The formula is printed on the page and the top three rows are decomposed input by input — a score nobody can decompose is a horoscope. The forecast is `(ceiling - lines) / (net lines per commit × commits per week)` and prints **`no trend`** under three commits, for a shrinking file, or for a window too short to give a rate (the rate divides by the measured age of the oldest commit inside it, so `ARGS="--since 1 day"` cannot reuse a 90-day pace). **Test contact comes from the lake** (`test_coverage.source_file` joined to `run_blobs`, a run's recorded blob compared with the blob git holds today): `3 tests` only when a run executed this exact blob, `stale` when it executed an older one, `none` when a blob-recording run exists and never touched it, `unknown (no lake run recorded a blob)` otherwise — a file that *happens* to be called `test_x.py` is not coverage. `ORPHANS` are **proposals, never deletions**: they need all three facts measured (no owner, contact `none`, fan-in 0), and with contact unknown the page prints `AUDIT FIRST` candidates with their last-touch dates instead of calling them untested. What it cannot see: fan-in for a path with no importer edge (`.svelte`, `.ts`, the `Makefile`), contact for a module no blob-recording run executed, and duplication (a separate seam). `ARGS=--json` is the same page as data; the tool refuses with exit `2` in a tree with no git history rather than ranking on nothing. A reader, not a gate: `make explain ARGS=upkeep` |
| `make verify-commit SHA=<sha>` | The proofs for **one commit**, in **one** job, in a detached tree at that sha (`git coworktree add --detach`, so the corpus travels and corpus-gated tests run instead of skipping to a false green): one line per proof with its exit code and its cost — `static_delta`, the touched tests (derived from `verify_tally`'s join, never a hand list), ruff/format/pyrefly scoped to the changed files, `check_sizes`, the `make explain` census (parsed, not tailed), the two doc guards, and a frontend row **only** when `.svelte`/`.ts` changed. A red row quotes the first failing line verbatim and the verdict repeats it; the whole output of every proof lands in `.cache/verify-commit/<sha>/`. `VC_BASE=origin/main` scopes it, not `BASE` (which is `origin/`-prefixed). A reader, not a gate: exit `0` whenever the table is produced, `2` when it could not measure (unknown sha, a base this repository lacks, no tree), `3` on a usage error. The pytest row runs the suite's own flags, so on a PR-sized diff it takes **minutes** (516 files, over 8 min measured 14 Dec) — that is the cost of it being one job instead of five |
| `make explain` | Every gate on one line: what it proves, roughly its cost, when it runs; the run ends with the census (how many gates name the decision they change, the declared `no call of their own` delete list with its cost, and the target line `<N> make targets · <n> with an entry · <n> alias · <n> declared non-gate · 0 unclassified` — the last number is the drift, and it is 0 because every target is classified in `scripts/explain_targets.py` (the mechanism and the aliases) and `scripts/explain_non_gates.py` (the declared non-gate rows): a gate, an alias that composes gates, or a declared non-gate such as a server, a setup step or an oracle whose exit code is not the answer; a new Makefile target with no classification fails `scripts/tests/test_explain_targets.py`), exiting 3 when a decision is blank or only restates the tool. `ARGS=<gate-or-rule-id>` prints first the decision the gate changes, then the failure it prevents (with the commit that paid for it), the common false causes, the smallest honest fix and the command that reproduces it — plus an `exit codes` block wherever the rc is overloaded (`observe`/`test-visible`: `2` means the tests passed but the observation is not evidence); `ARGS=<any-make-target>` answers an alias with the entries it composes (`docs`) and a declared non-gate with what it does and why it decides nothing (`lanes`, `cost`, `dev-api`, `mutation-score`); `ARGS="--from-log <path>"` reads a saved red log (ANSI/OSC-8 stripped) and prints every rule it matches, every distinct code with its count, worst rule first (`--all` prints past the first 8); `ARGS=--list` is `id<TAB>kind` for gates and `id<TAB>rule` for log rules, for another tool; a two-word `ARGS` (`ruff F401`, `observe run`) reaches the id lists instead of dying in argparse |
| `make report` | One page a stranger can read in five minutes, and **every row is a fact read from an artefact** — the defect corpus, a kill map each mutation probe left behind, `static_delta --base origin/main`, the size ledger, the example sweep, `make explain`'s own census and the studies' status — each printed with the command or path that produced it. Cheap facts (`check_sizes`, `static_delta`, the census, `mttc`) are measured on every run; the slow ones (the example sweep is 50 s, a probe is minutes) are captured into `harness/report/sources/` and name the sha and date they were taken at. A fact with no artefact prints **NOT MEASURED** with its reason and the page exits `2` — never a zero. `ARGS=--md` prints the same page as markdown, `ARGS=--capture` re-takes the slow artefacts, `ARGS=--check` fails when the committed page has drifted. A reader, not a gate: `make explain ARGS=report` says why |
| `make scorecard` | The harness's own bill: what it costs and whether anyone uses it, on one page (`harness/scorecard/scorecard.md` and `.html`), from the owners that already exist — `<runs>/receipts.jsonl` (runs, wall seconds, `cpu_s`, peak MB by family, kills, tool mix, adoption), `git worktree list` (trees ahead of `origin/main`, dirty trees, landing latency), the captured study table (each study's number, kill criterion and path) and the lanes' own logs (`evidence/worklogs/lanes/*.md`). It is the same renderer as `make report` and never restates that page's facts. A row with no artefact prints **NOT MEASURED** with its reason — `lane attribution` until a receipt carries `lane` (#170), `landing latency` until a lane stamps its end, `S3 cause` until a study has a result — and the page exits `2`. *Receipt-derived rows are volatile*: they move with use, not with a commit, so `ARGS=--check` compares only the row captured into `harness/scorecard/sources/` and returns `0` equal, `1` drift on a clean tree (with both values), `2` on a tree with uncommitted changes. `ARGS=--md` prints the markdown, `ARGS=--json` the same page as data, `ARGS=--capture` re-takes the study row from the gitignored `STUDIES.md`. What it cannot see: an unguarded command leaves no receipt (`find`, `explain`, `git grep`), a detached worktree has no branch to be ahead, and the costs of the slow paths it replaced are printed only for the pairs a receipt measured. A reader, not a gate: `make explain ARGS=scorecard` says why, and no CI workflow runs it (a runner's receipts are empty) |
| `make reds` | The reds this base carries, each **`fixed` or `accepted` with a reason, an owner and an expiry** in `evidence/reds.jsonl` — "pre-existing" is not a status (three lanes in one night each spent a turn proving a red was not theirs, and each was right and each still stood on a broken floor). It runs `scripts/tests` and `harness/tests` (about 140 s), then reads the ledger: the summary line (`Reds: 0 open · 2 accepted (1 expires this week) · 8 fixed this month`), a row per red, then `UNTRACKED (new)` for a red in the suite and in no row, `EXPIRED` for an acceptance past its date, `STILL RED` for a row marked fixed whose test is red in this run, and `REFUSED` for a row with no reason, no owner, no usable date, no `source` (every row declares `source: red|review`, and there is no default), no `id`, no usable `opened`, or a state that is none of `open|fixed|accepted`, a `red` row with no test, a `review` row that names one, a `review` row whose `found_by` cites nothing that resolves (a `evidence/reviews.jsonl#<id>`, a `evidence/reviews/<file>.md §<n>`, a `make <target>` or the `scripts/<name>.py` a gate runs), or an `id` that names two rows — one rule (`faults()` in `scripts/reds.py`) is what the printer and the ledger test both call, so neither can hold an axis the other does not know about. The one axis routed and not failed is the expiry: `reds.split` hands a malformed row back as a refusal and a lapsed acceptance back as a warning naming the row, its date and the reason it was accepted on (pytest prints it in the summary), because a date asks the accepting owner for a decision and no lane can fix another's acceptance from its own diff; `make reds` still exits `1` on it. That is the split `scripts/reviews.py` already keeps between `check()` and `--due`. **Three exits:** `0` nothing open and every acceptance valid; `1` an untracked, open, expired, refused or regressed red — all four are one fact, a red with no living answer; `2` it could not vouch for itself (a dirty tree, whose reds are a lane's and not the branch's, or a run that wrote no report — never `0 reds`). `ARGS=--json` prints the counts per ISO week and a `trend` line (`1 data point (no series yet)` when the ledger is one week old); `ARGS="--from <junit.xml>"` reads a report instead of running the suites, which is the cheap form for a lane with no CPU to spare. A landing is refused while it exits non-zero (`MANAGER.md`) |
| `make judge PLAN=<plan>` | The critic offline, in about a second and without a compose: a stored plan's `badness`, every decision row the composer recorded (`{kind, code, params}`), and each page's foot, interior air and largest mid-column hole. Takes the station bundle or the per-frame plan `cached_compose`/`scripts/page_png.py` already wrote (`--frame` picks inside a bundle, `ARGS="--pages 22,28 --rule cover"` narrows); a field the plan does not carry prints **NOT MEASURED** with its reason and exits `2`, never a zero. A reader, not a gate: `make explain ARGS=judge` |
| `make cover DAY=<day> FRAME=a4` | The front page in one screen: its band count and depth, the display step and the rung of the style's own ladder that step took, the `layout.cover.type_led` row the colophon prints, then foot · air · hole for every page. Reads this tree's compose entry for that day and frame, or the newest stored one labelled `STALE` with the key it did read; exit `2` wherever an asked fact is not on the plan — a pictured front has no display step, and says why. A reader, not a gate: `make explain ARGS=cover` |
| `make page-end PLAN=<plan>` | Why each page ended where it did, one line per page and frame, from the rows the composer already wrote: `desk` · whether its run ended and the page that carries it on (`run-ended=no(next p31)`) · its end mark · interior air · the material its desk left unprinted · the share the ladder measured · the outcome it reached (`band_form(rows,cause=chosen)`, `designed_air(0.47,cause=stories_taken)`, `band_rationed(no_material)`) · the foot it left — and where `Page.slack_px` and the air measure disagree, both numbers print (`final_slack=166(air-measure 208)`), because two owners state that foot. **A ladder row names a page by number and one desk can own several holes** (on 1 Dec a4, `desk:news` owned 14, 21 and 28), so a row is matched to the page that holds its ink and the distance prints as `offset=-7 (p28→p21)` rather than being rediscovered; `same-owner p14, p28` names the holes one owner-token match would conflate. `desk_unprinted` is exact only from a station bundle, and a bare per-frame plan says so; a page the ladder never named reads **NOT MEASURED** with its reason and exits `2`. A reader, not a gate: `make explain ARGS=page-end` |

| `make verdict` | The merge question: every module this change touches has an executed owner test at this sha, and no red is new. It runs no suite, only the lake; [testing-visibility.md](testing-visibility.md) §2b owns the clauses and the exit codes |
| `make verify-fast` | Advisory suite, not a merge gate: linters, type checks, fast tests |
| `make verify-full` | Fast checks, slow Python tests, Vitest and Playwright; CI also checks OpenAPI drift and Docker boot |
| `make flake-test FILES="a b" RUNS=10 [DBT=template] [SERVER=url]` | Repeat-run those test files in fresh processes with shuffled node order (a private database each with `DBT`) and name the nodes whose outcome varies, with the runs that diverged; bare `make flake-test` proves the instrument itself in seconds |
| `make flake-quarantine NODEID="<path>::<name>" WHY="one sentence" DAYS=14` | Hold one flaky test with a deadline in `harness/quarantine.toml`: the suite skips it while the entry holds, with the ledger and the date in the skip reason, and runs it for real the day that date has passed. `DAYS` is capped (the ledger reader prints the maximum), the writer refuses no reason, no nodeid and a nodeid no test matches, and `ARGS=--list` shows what is held and until when. `make verdict` prints the count, so the exemption is never silent |
| `make sabotage` | Prove every guard can fail: mutate one file per guard, assert the gate goes red for that guard's own reason, restore it byte-identical and assert green. It carries `--strict-coverage`, so a guard with no mutation — or a stub saying why one cannot be written — fails the run instead of being named debt, and it prints the four numbers a green is worth (guards · with a mutation · that bit · instruments with a parameter proof). ~48 s for 26 entries (measured 15 Dec; 32 s for 16 before it); run it in your own worktree (`--only NAME` runs one entry, `--list` the catalogue), and nightly in a detached worktree of the night's revision |
| `make docs` | Regenerates the OpenAPI schema and TypeScript client, then runs the two preset tests — an alias (`docs-openapi`, `docs-validate`) with no verdict of its own; `make docs-drift` is what turns a stale generated client red |
| `uv run harness/bin/harness.py --help` | Inspect change checks and private feedback commands |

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
