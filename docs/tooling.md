---
governs: Makefile scripts/verify_changed.py
verified: 2026-12-23
---

# Tooling and checks

Find the check for your change. Exit `2` means **NOT MEASURED**, never a pass; read the tool's last line. On a push the landing floor base is the push `before` sha; a landed receipt at or after it replaces it, a stale receipt behind it is ignored, and an unknown or non-ancestor before sha refuses exit `2`. CI nightly runs the full proof on the default branch (`main`); scheduled workflows run the default-branch commit, so they do not cover `revamp/backend-revamp` unless dispatched explicitly. Dispatch it on the revamp ref: `gh workflow run nightly.yml --ref revamp/backend-revamp -f ref=revamp/backend-revamp`; an empty input (`--ref revamp/backend-revamp` alone) and an explicit same-branch `-f ref=` share one concurrency queue and lake-lineage key. `make verify-full` is its local equivalent, not a PR prerequisite, and a nightly failure is a report rather than a merge gate.

CI runs the `verify` workflow once per lane pull request; lane pushes do not trigger a second run, while pushes to `main` and `land/**` and manual `workflow_dispatch` still run it. Concurrency keys on event and ref, so a new commit supersedes only that pull request's older run. The `static` job owns the whole-tree vulture at 100% confidence and the PII scrub. Doc citations and the other doc sweeps run inside `verify-changed`'s static stage; `make verify-static`'s remaining whole-tree checks (`make reachable ARGS=--check`, `make check-perf`) stay local-only.

## Test memory bands

Light selection runs `uv run pytest <selected> -m "not slow and not heavy"` under `scripts/memguard.sh <cap> <timeout>`. Price it first with `make cost CMD='pytest <selected>' ARGS='--cap <MB>'`: committed per-file peaks live in `scripts/memory_baseline.jsonl`, a newer local row in `.cache/tdt-visibility/memory.jsonl` (`make cost ... ARGS=--record`) wins, and an unmeasured file stays unknown. Peaks accumulate across files in one process (a 13-file light selection was killed at 1016 MB under a 900 MB cap), so split when the bound exceeds the cap and never quote the sum as a peak.

Tests marked `heavy` — `backend/tests/test_picture_slice.py` (1332 MB; down from a 1913 MB kill at 1200 MB after `backend/app/core/subject_inference.py` serialized the ONNX session), `backend/tests/test_subject_mask_model.py` (910 MB), `backend/tests/test_picture_poster_facts.py` (988 MB) and `backend/tests/test_picture_poster_facts_model.py` (911 MB) — and slow `backend/tests/test_curated_every_item_once.py` (a mixed 5-file run hit 2830 MB and timed out at 300 s; isolated peak not recorded) run one file at a time under a cap at or above their recorded peak. Take the single heavy-test lock only for a heavy run and release it at exit; light tests do not take it and must not wait behind a heavy queue.

## Day names

Day names in `page_png.py`, `reel.py`, `loop.py` and `refetch_predating.py` go through `scripts/edition_reel/day_input.py::select_day`: pass an exact eligible stem (`--day live-2026-11-16`, `--days day-2026-12-02@<hash>`) or a bare date/unique shorthand; an ambiguous name prints its choices. A missing picture prints the exact `reel warm --corpus … --measured … --days <stem>` recovery command.

## Check a change

| Command | Use |
|---|---|
| `make verify-changed BASE=<sha>` | Primary local check: scoped linters, doc sweeps and diff-owned tests; fast-suite fallback when selection cannot attribute. The run and `ARGS=--plan` print selected/skipped changed-path obligation witnesses; obligation modules stay internal to this gate and the lake. |
| `make prepush [BASE=<sha>]` | The one local pre-push route: `git diff --check`, documented examples, then the CI landing floor without the private-corpus stage; pins are checked read-only (`rederive.py --check`) so the tree is never rewritten; one line per stage, exit 0 green / 1 red / 2 NOT MEASURED with red outranking NOT MEASURED. Prints `not reproduced locally` for CI work (static, frontend, e2e, security, docker-boot, env-matrix and backend CI-only steps); `ARGS=--dry-run` audits nightly/verify triggers and prints the CI jobs and aggregator note. |
| `make tests FILES="<path> [<path>]" WHY="<reason>"` | One pytest selection, recorded in the [test-visibility lake](testing-visibility.md); wide explicit selections run as a bounded concurrent worker-recycling pool under one observed run. |
| `make verdict BASE=<sha>` | Merge gate from the lake: every touched module has an executed owner test at this sha and no new red. |
| `make verify-static-delta BASE=<sha>` | Fails only on static failures this tree introduces. |
| `make check-sizes-changed BASE=<sha>` | Size budgets for the files you changed. |
| `make check-perf` | Performance snapshot against committed baselines. |
| `make flake-test` | Repeat-run test files in fresh processes; name the nodes whose outcome varies. |
| `make flake-quarantine NODEID="<path>::<name>" WHY="<reason>" DAYS=14` | Hold a flaky test in `harness/quarantine.toml` until `DAYS`; `make verdict` prints the count. |
| `make cost CMD='<command>'` | Price a pytest selection before running it. |
| `make explain ARGS=--map` | Every target: what it proves and its cost. |
| `make search TERM="<pattern>"` | Find where a string appears across tracked files; exit `2` means the search did not run. |
| `make config KEY=<name> PROFILE=development|test|production` | Explain one setting, or show profile-resolved effective defaults. |
| `uv run python scripts/config_explain.py --check-env-example` | Check `.env.example` is bootable and every declared setting is described. |

Wide explicit selections (more than 64 existing test files, no fail-fast, nodeids or collection-only flags) use the same xdist width as a pool of fresh pytest processes, one chunk at a time per worker, so fixtures never accumulate across a whole-branch run. Recorded heavy files (at least 60 s of lake duration or 1500 MB of recorded peak) run alone, the rest pack under 24 files / 30 s of recorded work, and chunks run longest-first. Every child carries one shared `PYTEST_XDIST_TESTRUNUID` (keeping per-worker databases and the run-private night cache shared), a stable pool-slot `PYTEST_XDIST_WORKER` (`gw0`…) when the caller ran with xdist width, and the caller's remaining flags with xdist parallelism stripped; the observer still sees one run with merged counts and JUnit. Each batched run prints `budget: N chunk(s) on W worker(s), estimated S s of T s`, derived from recorded lake durations (unknown files priced at 20 s) and longest-first makespan; `T` is the caller's `TDTOBS_TESTS_TIMEOUT`/`TIMEOUT` and the line says whether the selected work fits.

Test traps: printed-page geometry tests are local-only because Linux and macOS line boxes differ (`frontend/playwright.config.ts`); composer goldens are exact and reviewed, never self-updating. Tests never spend the machine's matte models: the autouse isolation clears ambient `MATTE_*` variables, points `MATTE_MODEL_DIR` at an empty directory and restores the product tools file; a test that needs a model states its own fake or path. Database and schedule traps: [development databases](development-databases.md).

Setup: [development setup](development-setup.md) · [databases](development-databases.md) · [self-host and operators](../README.md#self-host-with-docker) · [test visibility lake](testing-visibility.md) · [script roles](../scripts/CONTEXT.md).
