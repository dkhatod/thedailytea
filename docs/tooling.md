---
governs: Makefile scripts/verify_changed.py scripts/derive_manifest.py scripts/derive_gate.py scripts/rederive.py scripts/wave_materialize.py scripts/wave_source.py tools/openapi_codegen.py tools/schema_doc.py scripts/check_perf.py harness/perf/journeys.toml scripts/perf_baseline.json
verified: 2026-12-31
---

# Tooling and checks

Find the check for your change. Exit `2` means **NOT MEASURED**, never a pass — always read the tool's last line. On a push the landing floor base is the push `before` sha; a landed receipt at or after it replaces it, a stale receipt behind it is ignored, and an unknown or non-ancestor before sha refuses exit `2`.

## CI workflows at a glance

- **Pull requests (`verify.yml`):** Runs once per PR (no duplicate lane push run). The required check `backend` is a fail-closed aggregate over parallel jobs:
  - `plan` (path gates, shard matrix) · `backend-test` (matrix via `scripts/verify_shard.py --cap 210 --jobs 4 --manifest`) · `backend-fallback` (whole-suite fallback for unattributable diffs)
  - `backend-test`'s 210 s cap leaves observer-finalization and runner-variance headroom over the measured 108-145 s healthy shard wall; 140 s killed an all-green 48/48 shard at 141 s in run 52938544864 attempt 1 shard 5 and a 417/420 shard at 145 s in run 52957735502 attempt 1 shard 4, while the 10-minute job timeout still bounds a hung shard.
  - `backend-floor` (checks-only landing floor) · `static` (vulture, scrub, OpenAPI drift, report drift, `import-linter`, seam gate, static stage)
  - `frontend` (Vitest) · `frontend-check` (`svelte-check`) · `e2e` (Playwright) · `security` (zizmor, pip-audit, gitleaks) · `docker-boot` · `env-matrix` · `drills` (D1/D2/D4 fault drills with Postgres)
  - `telemetry` (`if: always()`, non-blocking): merges shard reports, uploads visibility, posts PR comment.
- **Nightly (`nightly.yml`):** Runs the full proof on the default branch (`main`); scheduled workflows run the default-branch commit, so they do not cover `revamp/backend-revamp` unless dispatched explicitly. Dispatch manually on `revamp/backend-revamp` (an empty input `--ref revamp/backend-revamp` alone and an explicit same-branch `-f ref=` share one concurrency queue and lake-lineage key):
  ```sh
  gh workflow run nightly.yml --ref revamp/backend-revamp -f ref=revamp/backend-revamp
  ```
  `make verify-full` is its local equivalent, not a PR prerequisite, and a nightly failure is a report rather than a merge gate.
- **Manual profile dispatch (`verify.yml`):** Replace diff selection with the tracked duration profile (`backend/tests/test-durations.json`: 142 files / 1,530 tests, K=14 DB-free shards):
  ```sh
  gh workflow run verify.yml --repo dkhatod/thedailytea --ref <branch> -f base=<sha> -f selection=profile
  ```
  *(This profile workload is separate from the 11,087-test full Python `land-suite`, ~26 min baseline.)*
- **Operational notes:**
  - `CI_SHARDS=1` (repo variable) rolls the matrix back to one shard without reverting the workflow.
  - `scripts/install_uv_ci.sh` installs pinned `uv==0.12.19` with bounded timeouts.
  - `docker-boot` builds cache-free (`INSTALL_STEALTH=1` default, `INSTALL_STEALTH=0` lean opt-out). Chromium installs without `--with-deps`; WebKit keeps `--with-deps`.
  - Shard installs are cached Chromium only (`needs_frontend` shards run Python tests, whose `edition_reel` shots launch Chromium; no shard runs WebKit). The fallback installs the same cached Chromium and adds `--with-deps webkit` only when the plan's `needs_webkit` is true because the selected frontend test is `frontend/src/routes/archive/archive.e2e.ts` (the `make tests-fe` no-FILES @smoke floor is Chromium-only). Browser caches are keyed by runner OS, browser set and `frontend/package-lock.json` (the Playwright version), so repeated shard/fallback runs restore `~/.cache/ms-playwright` instead of re-downloading.
  - Chromium-only installs (e2e, land-suite, backend-test shards) download the browser without `--with-deps`: in run 52291736111 apt spent 343 s of the 355 s Chromium install on 9 font/xfont packages over a slow mirror while ubuntu-latest already provided every Chromium shared library, and in runs 52868216490/52890623799 attempt 1 the shards' needless `--with-deps chromium webkit` apt install spent all 420 s on the Ubuntu mirror before any browser download or test ran; only WebKit installs (whose 187 system packages are not on the runner image) keep `--with-deps`.
  - `docker-boot` stays cache-free: the earlier `type=gha,mode=max` overlay (with `.github/actions/export-cache-env`) was removed after exact-head CI run 52444539220 (5cfee7508) measured `docker-boot 237 s wall` / build step 219 s, of which the `mode=max` cold export cost 138.0 s (preparing 42.2 s + sending 95.8 s, 0 CACHED). The measured 138.0 s penalty on a cold cache outweighed the unmeasured warm benefit, so the overlay, local action and `COMPOSE_FILE` wiring are absent; local compose stays cache-free with no registry login, secret or new permission.

## Performance snapshot pin

`make check-perf` compares the committed snapshot (`harness/perf/eval.json`) against `scripts/perf_baseline.json` (~0.05 s, no database). It is **not** a live benchmark — run `make eval ARGS=--record` under the heavy lock to measure the tree.

| File | Role |
|---|---|
| `harness/perf/journeys.toml` | Rows, `[contract]` keys, and absolute targets |
| `scripts/perf_baseline.json` | Committed pins (per-frame RSS target: 350 MB with `TDT_COMPOSE_WORKERS=1`) |
| `scripts/check_perf.py` | Gate; missing/null p95, RSS, or wrong pool exits `2` (`NOT MEASURED`) |
| `scripts/perf_raise_reasons.json` | Required `{reason, owner, expiry}` row for any raised pin |

`--write` records lower values and first measurements only.

## Test memory bands

- **Light selection:** Run `uv run pytest <selected> -m "not slow and not heavy"` under `scripts/memguard.sh <cap> <timeout>`. Price it first with `make cost CMD='pytest <selected>' ARGS='--cap <MB>'` (reads `scripts/memory_baseline.jsonl` and local `.cache/tdt-visibility/memory.jsonl`; unmeasured files stay `UNKNOWN`).
- **Peaks accumulate per process:** Split a batch when its estimated bound exceeds the cap — never quote the sum as a peak.
- **Heavy tests (run one file at a time under the heavy lock):**
  - `backend/tests/test_picture_slice.py` (1,332 MB recorded peak)
  - `backend/tests/test_subject_mask_model.py` (910 MB)
  - `backend/tests/test_picture_poster_facts.py` (988 MB)
  - `backend/tests/test_picture_poster_facts_model.py` (911 MB)
  - `backend/tests/test_curated_every_item_once.py` (`slow`; mixed 5-file run hit 2,830 MB / 300 s timeout)

## Day names

Day names in `page_png.py`, `reel.py`, `loop.py`, and `refetch_predating.py` go through `scripts/edition_reel/day_input.py::select_day`. Pass an exact stem (`live-2026-11-16`, `day-2026-12-02@<hash>`) or an unambiguous bare date shorthand. Missing pictures print the exact `reel warm` recovery command.

## Compose cache retention

`make warm-compose` populates `harness-local/cache/compose` (dry-run by default for pruning; pass `ARGS=--apply` to delete).

| Command / env var | Behavior |
|---|---|
| `make cache-prune [ARGS=--apply]` | Removes units older than `COMPOSE_CACHE_TTL_DAYS` (14), then oldest-mtime first until under `COMPOSE_CACHE_MAX_BYTES` (2 GiB) |
| `make cache-clear [ARGS=--apply]` | Removes every inactive unit |
| `COMPOSE_CACHE_ACTIVE_GRACE_SECONDS` | Default `300`; protects active units alongside `nights/<key>.lock` and `.retention.lock` |

Nothing prunes automatically during compose. One plan pickle is ~305 MB, so prefer `cache-prune` over `cache-clear`.

## Derived ownership and source-only waves

`scripts/derive_manifest.py` is the single owner of generated paths (`uv run python scripts/rederive.py --ownership` prints every class, owner, writer and check/refresh command).

| Class | Examples | Who writes it |
|---|---|---|
| `tree` | Concepts, inventory, reachable pins, size budgets, `styleRows.ts`, `curated-fonts.css`, `shipped-assets-pins.json` | `rederive.py` (integration) |
| `line` | `PINNED_*` / `EXPECTED` lines in the two pin tests | `rederive.py` (hand lines stay source-owned) |
| `codegen` | `openapi.json`, `frontend/src/lib/api/generated/client.ts` | `make docs-openapi` (checked by `make docs-drift`) |
| `section` | `docs/schema.md` §3 (`GENERATED-DDL` markers) | `scripts/gen_schema_doc.py` (DB at Alembic head; exit `2` if unreachable) |
| `commit` | Report page, wall stamps | `rederive.py --commit` (preserves parent HEAD dates) |
| `union` | `scripts/size_debt_reasons.json`, `backend/vulture_whitelist.py`, listed docs hubs | Source-editable; merged deterministically at wave tip via `union_merge` |
| `hand` | `scripts/view.py`, `backend/vulture_baseline.txt` | Source owners (never resolve to `--ours`) |

**Source PRs vs. integration:**

- Source PRs run the source gate (`scripts/rederive.py --source-check`): rejects edits to manifest-owned derived paths, checks source ceilings/reasons/exports/anchors, and defers exact generated bytes and wall certificates as `DEFERRED/UNKNOWN`. Set `DERIVED_SOURCE_ONLY=0` to roll back to exact integration checks.
- Derived-only PRs and wave-materialized PRs (`wave source-only: PR #N @ <sha>` followed by `chore(derived): refresh ...`) route to the exact integration floor (`make walls-refresh`, `make tip-audit ARGS=--require-tip`, `rederive --check`, `make docs-drift`).
- The edition response DTOs are contract-owned in `backend/app/curated/contracts/edition_response.py` (`x-contract=edition-response`, version `1`) and project through the codegen pair; `backend/tests/test_edition_contract_projection.py` and `scripts/tests/test_edition_projection.py` bind contract fields to OpenAPI, make a seeded contract field change stale the pair, and red a regenerated consumer compile after a seeded field rename.
- **Wave materialization:**
  ```sh
  uv run python scripts/wave_materialize.py --base <frozen-sha> --pr N=<head> ... \
    --preflight <merge_train.json> --review-dir <reviews> --receipt <path>
  ```
  Prechecks source equivalence, runs codegen once, runs `size_pins.py --write --why`, runs `rederive --commit` (including disposable-DB `docs/schema.md` §3), rechecks equivalence, and writes a blob receipt. Exits `2` (`NOT MEASURED`) if codegen or DB is unavailable; never pushes or merges.

## Size budgets and justified raises

`scripts/check_sizes.py` enforces **700 lines** for scoped Python files and **1,900 lines** for `frontend/src` Svelte files. Every scoped file ≥50 lines has a recorded budget equal to its current line count (`100 %` is normal). Split by responsibility when a file outgrows its role — never compress code or raise a ceiling.

```bash
uv run python scripts/check_sizes.py --write <path>                    # record a split or shrink; refuses a raise
uv run python scripts/size_pins.py --check                             # drift: stale/unrecorded rows or pin mismatch
uv run python scripts/size_pins.py --write                             # lower stale rows, record new >=50-line files
uv run python scripts/size_pins.py --write --why "<reason>"            # justify a within-ceiling raise
uv run python scripts/size_pins.py --write --why-row path.py="<reason>" # repeatable per-row reason
```

- Every within-ceiling raise needs a **fresh** reason (absent or changed against the base ref) in `scripts/size_debt_reasons.json`.
- Above-ceiling raises refuse even with `--why`.
- Never hand-edit `scripts/size_budgets.json`, `scripts/size_debt_reasons.json`, or `PINNED_*` constants in `scripts/tests/test_check_sizes_write_tree.py`.

## Check a change

| Command | Use |
|---|---|
| `make verify-changed BASE=<sha>` | Primary local check: the diff whitespace/EOF check (`git diff --check <base>` in the static stage, shared with CI and local `make verify-static-changed`), scoped linters, doc sweeps, source derived gate, and diff-owned tests (fast-suite fallback if unattributable). Supports `ARGS=--plan`, read-only `ARGS='--scope edit|domain|prepush|candidate|audit'`, and `ARGS='--shard-plan [--shards K] [--durations PATH]'`. |
| `make prepush [BASE=<sha>]` | Local pre-push route: `git diff --check`, documented examples, and CI landing floor (exit `0` green / `1` red / `2` NOT MEASURED). CI-only work prints `not reproduced locally`; `ARGS=--dry-run` audits nightly/verify triggers and prints the CI jobs and aggregator plan. |
| `make tests FILES="<path> [<path>]" WHY="<reason>"` | Run one pytest selection and record it in the [test-visibility lake](testing-visibility.md). |
| `make verdict BASE=<sha>` | Merge gate from the lake: every touched module has an executed owner test at this SHA and no new red. |
| `make verify-static-delta BASE=<sha>` | Fails only on static failures introduced by this tree. |
| `make check-sizes-changed BASE=<sha>` | Size budgets for changed files only. |
| `make check-perf` | Committed snapshot pin check ([Performance snapshot pin](#performance-snapshot-pin)). |
| `make flake-test` | Repeat-run tests in fresh processes to detect flakiness. |
| `make flake-quarantine NODEID="<path>::<name>" WHY="<reason>" DAYS=14` | Hold a flaky test in `harness/quarantine.toml` with an expiry. |
| `make cost CMD='<command>'` | Price a pytest selection before running it. |
| `make explain ARGS=--map` | Every Make target, what it proves, and its cost. |
| `make search TERM="<pattern>"` | Search tracked files; exit `2` means the search did not run. |
| `make config KEY=<name> PROFILE=development|test|production` | Show effective default and origin for one setting. |
| `uv run python scripts/config_explain.py --check-env-example` | Verify `.env.example` boots and documents every declared setting. |

- **Floor diagnostics:** `scripts/land_rows.py` leads an `owner-tests` row with its NOT MEASURED refusal, derived red, static red or red receipt (never the `verify-changed: base …` line alone), and appends deduped `red:` FAILED/ERROR nodeids, bounded `assertion:` excerpts, at most two `static: <sub-check>: <diagnostic>` lines naming the failing `verify-static-changed` sub-check (census, doc headings/freshness/citations, vocab, reachable, ruff check/format, vulture, pyrefly, sizes, comments, layout-invariants, contracts, or one bounded fallback diagnostic), and `derived:` lines naming the failing derived check command; `scripts/landing/red_rows.py` owns that bounded, sanitized formatting and the raw child log stays in CI.
- **Test traps:** Printed-page geometry tests are local-only because Linux and macOS line boxes differ (`frontend/playwright.config.ts`); composer goldens are exact and reviewed, never self-updating. Tests never spend the machine's matte models: the autouse isolation clears ambient `MATTE_*` variables, points `MATTE_MODEL_DIR` at an empty directory and restores the product tools file; a test that needs a model states its own fake or path. Database and schedule traps: [development databases](development-databases.md).

Setup: [development setup](development-setup.md) · [databases](development-databases.md) · [self-host and operators](../README.md#self-host-with-docker) · [test visibility lake](testing-visibility.md) · [script roles](../scripts/CONTEXT.md).
