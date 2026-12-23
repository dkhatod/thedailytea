---
governs: Makefile scripts/verify_changed.py
verified: 2026-12-22
---

# Tooling and checks

Find the check for your change. Exit `2` means **NOT MEASURED**, never a pass; read the tool's last line. On a push the land-check base is the push `before` sha; a landed receipt at or after it replaces it, a stale receipt behind it is ignored, and an unknown or non-ancestor before sha refuses exit `2`.

## Check a change

| Command | Use |
|---|---|
| `make verify-changed BASE=<sha>` | Primary local check: scoped linters, doc sweeps and diff-owned tests; fast-suite fallback when selection cannot attribute. |
| `make land-check [BASE=<sha>]` | Full CI-parity pre-PR/pre-push floor (owner-tests plus the other floor stages). |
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
| `uv run python scripts/config_explain.py --check-env-example` | Check `.env.example` is bootable and every declared setting is described. |

Test traps: printed-page geometry tests are local-only because Linux and macOS line boxes differ (`frontend/playwright.config.ts`); composer goldens are exact and reviewed, never self-updating. Tests never spend the machine's matte models: the autouse isolation clears ambient `MATTE_*` variables, points `MATTE_MODEL_DIR` at an empty directory and restores the product tools file; a test that needs a model states its own fake or path. Database and schedule traps: [development databases](development-databases.md).

Setup: [development setup](development-setup.md) · [databases](development-databases.md) · [self-host and operators](../README.md#self-host-with-docker) · [test visibility lake](testing-visibility.md) · [script roles](../scripts/CONTEXT.md).
