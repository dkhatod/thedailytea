---
governs: Makefile scripts/verify_changed.py scripts/derive_manifest.py scripts/rederive.py scripts/wave_materialize.py
verified: 2026-12-24
---

# Tooling and checks

Find the check for your change. Exit `2` means **NOT MEASURED**, never a pass; read the tool's last line. On a push the landing floor base is the push `before` sha; a landed receipt at or after it replaces it, a stale receipt behind it is ignored, and an unknown or non-ancestor before sha refuses exit `2`. CI nightly runs the full proof on the default branch (`main`); scheduled workflows run the default-branch commit, so they do not cover `revamp/backend-revamp` unless dispatched explicitly. Dispatch it on the revamp ref: `gh workflow run nightly.yml --ref revamp/backend-revamp -f ref=revamp/backend-revamp`; an empty input (`--ref revamp/backend-revamp` alone) and an explicit same-branch `-f ref=` share one concurrency queue and lake-lineage key. `make verify-full` is its local equivalent, not a PR prerequisite, and a nightly failure is a report rather than a merge gate.

CI runs the `verify` workflow once per lane pull request; lane pushes do not trigger a second run, while pushes to `main` and `land/**` and manual `workflow_dispatch` still run it. Concurrency keys on event and ref, so a new commit supersedes only that pull request's older run. The `static` job owns the whole-tree vulture at 100% confidence and the PII scrub. Doc citations and the other doc sweeps run inside `verify-changed`'s static stage; `make verify-static`'s remaining whole-tree checks (`make reachable ARGS=--check`, `make check-perf`) stay local-only.

## Test memory bands

Light selection runs `uv run pytest <selected> -m "not slow and not heavy"` under `scripts/memguard.sh <cap> <timeout>`. Price it first with `make cost CMD='pytest <selected>' ARGS='--cap <MB>'`: committed per-file peaks live in `scripts/memory_baseline.jsonl`, a newer local row in `.cache/tdt-visibility/memory.jsonl` (`make cost ... ARGS=--record`) wins, and an unmeasured file stays unknown. Peaks accumulate across files in one process (a 13-file light selection was killed at 1016 MB under a 900 MB cap), so split when the bound exceeds the cap and never quote the sum as a peak.

Tests marked `heavy` — `backend/tests/test_picture_slice.py` (1332 MB; down from a 1913 MB kill at 1200 MB after `backend/app/core/subject_inference.py` serialized the ONNX session), `backend/tests/test_subject_mask_model.py` (910 MB), `backend/tests/test_picture_poster_facts.py` (988 MB) and `backend/tests/test_picture_poster_facts_model.py` (911 MB) — and slow `backend/tests/test_curated_every_item_once.py` (a mixed 5-file run hit 2830 MB and timed out at 300 s; isolated peak not recorded) run one file at a time under a cap at or above their recorded peak. Take the single heavy-test lock only for a heavy run and release it at exit; light tests do not take it and must not wait behind a heavy queue.

## Day names

Day names in `page_png.py`, `reel.py`, `loop.py` and `refetch_predating.py` go through `scripts/edition_reel/day_input.py::select_day`: pass an exact eligible stem (`--day live-2026-11-16`, `--days day-2026-12-02@<hash>`) or a bare date/unique shorthand; an ambiguous name prints its choices. A missing picture prints the exact `reel warm --corpus … --measured … --days <stem>` recovery command.

## Derived ownership and source-only waves

`scripts/derive_manifest.py` is the one owner of generated paths: `uv run python scripts/rederive.py --ownership` prints each path's class, owner, writer and check/refresh command. `tree` paths (concepts, inventory, reachable pins, size budgets, `frontend/src/lib/settingsV5/generated/styleRows.ts` and `frontend/src/lib/curated/curated-fonts.css`), `line` paths (only the pinned `PINNED_*` / `EXPECTED` lines inside the two pin tests are integration-owned; hand test content stays source-owned), `codegen` (`openapi.json` and `frontend/src/lib/api/generated/client.ts`, written by `make docs-openapi` and checked by `make docs-drift`), and `commit` paths (report page, wall stamps) refresh through their writers and re-derive. `docs/schema.md` section 3 is a `section` class: only the block between the `GENERATED-DDL` markers is generated (writer `scripts/gen_schema_doc.py`, needing a migrated database); hand prose outside the markers stays source-owned. `hand` paths such as `scripts/view.py` and `backend/vulture_baseline.txt` have source owners and never resolve to `--ours`. A hand conflict, a line-class hand-line conflict, a generated section conflict, a codegen conflict and any unlisted path stop naming the owner; only whole-derived tree/commit or pinned-line-only conflicts resolve mechanically. Coverage is fail-closed: `rederive.py --check` and `--ownership` refuse exit 2 when an owned path has no writer/check, an artifact output is unowned, section markers are missing or repeated, a documented generated path is absent from the manifest, or a documented generated path is classified hand.

`uv run python scripts/wave_materialize.py --base <frozen-sha> --pr N=<head> ... --preflight <merge_train queue JSON> --review-dir <reviews> --receipt <path>` builds a local source-only wave branch from the frozen base and PR heads, verifies the live base remotely, prechecks source equivalence on the source-only tip before creating a branch/worktree or running codegen, materializes codegen once and runs `rederive --commit` once in a temporary worktree, rechecks source equivalence at the wave tip, then writes a receipt mapping every reviewed head source blob to the wave-tip blob (byte-identical, `base_merge_exact` when the tip equals the clean base+PR merge preserving PR hunks with base-only changes, line hand-lines exact, section hand text exact, or declared delta metadata covering the merge-tip blob). Any refusal removes a newly created wave branch, worktree and receipt while preserving pre-existing refs. A source PR that changes the generated schema block is refused rather than silently dropped, because the materializer cannot regenerate it offline. Per-PR exact-SHA review JSON, `review_currency` exit 0, required PR CI, mergeability, owner holds and revamp criteria disposition `PASS` stay required; a missing or non-PASS disposition refuses. Codegen failure or offline **exit 2 NOT MEASURED** and writes no receipt; the materializer never pushes or merges and leaves normal merge, review and CI authority unchanged.

## Size budgets and justified raises

`scripts/check_sizes.py` owns the scope ceilings: 700 lines for scoped Python files and 1900 for `frontend/src` Svelte files. Every scoped file at or above 50 lines has a recorded budget in `scripts/size_budgets.json`; a recorded budget equals its measured line count, so 100 % is the normal state, not leftover headroom. Split a file by responsibility when it outgrows its role; never compress code to pass, never raise a ceiling, and never hand-edit `scripts/size_budgets.json`.

```bash
uv run python scripts/check_sizes.py --write <path>     # record a split or shrink; refuses a raise
uv run python scripts/size_pins.py --check               # drift: stale/unrecorded rows or pin mismatch
uv run python scripts/size_pins.py --write               # lower stale rows, record unrecorded >= 50 files
uv run python scripts/size_pins.py --write --why "<reason>"
```

A recorded row may rise only within its scope ceiling and only with a fresh written reason: every raise needs `--why` when written, including a path that already carries a reason, and the reason must be absent or changed against the base ref. `scripts/size_pins.py --write --why "<reason>"` records the raise and overwrites the reason in `scripts/size_debt_reasons.json`; without `--why` the raise refuses with split guidance, above-ceiling raises refuse even with `--why`, and `--check` names an unreasoned or stale-reason hand edit as drift against `PINNED_BUDGETS` and `HEAD`. Every new or recorded row over its ceiling keeps a written reason in the same file (`{path: reason}`); `check_sizes.py --changed <base> --base <base>` refuses a branch that raises a budget without a reason that is fresh against the base. `scripts/size_pins.py` re-pins `PINNED_ROWS_50`, `PINNED_WRITTEN_50` and `PINNED_BUDGETS` in `scripts/tests/test_check_sizes_write_tree.py`; never edit those constants or the budget/reasons JSON by hand.

## Check a change

| Command | Use |
|---|---|
| `make verify-changed BASE=<sha>` | Primary local check: scoped linters, doc sweeps, changed-path derived checks (size pins, concepts, scripts inventory, wall signal/audit; wall refresh deferred) and diff-owned tests, including declared guard rows for changed source trees (seam/config/owner, raw-spawn, skip guards) so unchanged guards in a touched root run in the PR floor; fast-suite fallback when selection cannot attribute. The run and `ARGS=--plan` print selected/skipped changed-path obligation witnesses and their enforced/deferred commands; obligation modules stay internal to this gate and the lake. Read-only shadow reconciliation uses the same route: `ARGS='--scope edit|domain|prepush|candidate|audit' [--explain <claim>] [--json] [--plan]` runs no child, writes no lake row or pin, prints dispositions/unknown holds with one fix-bearing next action and never computes approval; no `--scope` keeps today's strict gate. |
| `make prepush [BASE=<sha>]` | The one local pre-push route: `git diff --check`, documented examples, then the CI landing floor without the private-corpus stage; pins are checked read-only (`rederive.py --check`) so the tree is never rewritten; one line per stage, exit 0 green / 1 red / 2 NOT MEASURED with red outranking NOT MEASURED. Prints `not reproduced locally` for CI work (static, frontend, e2e, security, docker-boot, env-matrix and backend CI-only steps); `ARGS=--dry-run` audits nightly/verify triggers and prints the CI jobs and aggregator note. |
| `make tests FILES="<path> [<path>]" WHY="<reason>"` | One pytest selection, recorded in the [test-visibility lake](testing-visibility.md). |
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

Test traps: printed-page geometry tests are local-only because Linux and macOS line boxes differ (`frontend/playwright.config.ts`); composer goldens are exact and reviewed, never self-updating. Tests never spend the machine's matte models: the autouse isolation clears ambient `MATTE_*` variables, points `MATTE_MODEL_DIR` at an empty directory and restores the product tools file; a test that needs a model states its own fake or path. Database and schedule traps: [development databases](development-databases.md).

Setup: [development setup](development-setup.md) · [databases](development-databases.md) · [self-host and operators](../README.md#self-host-with-docker) · [test visibility lake](testing-visibility.md) · [script roles](../scripts/CONTEXT.md).
