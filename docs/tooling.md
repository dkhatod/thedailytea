---
governs: Makefile scripts/verify_changed.py
verified: 2026-12-23
---

# Tooling and checks

Find the check for your change from the question you are asking. Exit `2` means **NOT MEASURED**, never a pass; read the tool's last line. On a push the land-check base is the push `before` sha; a landed receipt at or after it replaces it, a stale receipt behind it is ignored, and an unknown or non-ancestor before sha refuses exit `2`. CI nightly runs the full proof on `main`; `make verify-full` is its local equivalent, not a PR prerequisite, and a nightly failure is a report rather than a merge gate.

## Test memory bands

Light selection runs `uv run pytest <selected> -m "not slow and not heavy"` under `scripts/memguard.sh <cap> <timeout>`. Price it first with `make cost CMD='pytest <selected>' ARGS='--cap <MB>'`: committed per-file peaks live in `scripts/memory_baseline.jsonl`, a newer local row in `.cache/tdt-visibility/memory.jsonl` (`make cost ... ARGS=--record`) wins, and an unmeasured file stays unknown. Peaks accumulate across files in one process (a 13-file light selection was killed at 1016 MB under a 900 MB cap), so split when the bound exceeds the cap and never quote the sum as a peak.

Tests marked `heavy` — `backend/tests/test_picture_slice.py` (1332 MB; down from a 1913 MB kill at 1200 MB after `backend/app/core/subject_inference.py` serialized the ONNX session), `backend/tests/test_subject_mask_model.py` (910 MB), `backend/tests/test_picture_poster_facts.py` (988 MB) and `backend/tests/test_picture_poster_facts_model.py` (911 MB) — and slow `backend/tests/test_curated_every_item_once.py` (a mixed 5-file run hit 2830 MB and timed out at 300 s; isolated peak not recorded) run one file at a time under a cap at or above their recorded peak. Take the single heavy-test lock only for a heavy run and release it at exit; light tests do not take it and must not wait behind a heavy queue.

## Check a change

Choose one of the four front-door commands. They read the same changed-path selection, fail closed on exit `2`, and never weaken a witness.

| Question | Command | What it answers |
|---|---|---|
| Did my change break something? | `make verify-changed BASE=<ref>` | Runs the wall-stamp signal, the read-only derived-pin check, scoped linters, doc sweeps and the diff-owned tests; prints selected/skipped changed-path obligation witnesses. `ARGS=--plan` prints the plan and obligation witnesses without running the gate. |
| Is this ready to push or open a PR? | `make land-check [BASE=<ref>]` | The CI-parity floor using the same selection: wall signal, owner tests (`verify-changed`), parity trio, sizes, static delta, comments, derived pins, tip-audit and corpus quality, one line per stage. |
| Is this safe to merge? | `make verdict BASE=<ref>` | The lake answer: every touched module has an executed owner test at this sha and no new red. No run in the lake is `UNKNOWN`, never a pass. |
| Is the whole tree still sound? | `make verify-full` | The local nightly soak: the fast gate, slow tests and frontend tests. Not a PR gate. |

Supporting commands answer one follow-up question after a front-door command:

| Command | Use |
|---|---|
| `make tests FILES="<path> [<path>]" WHY="<reason>"` | One pytest selection, recorded in the [test visibility lake](testing-visibility.md). |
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

`make land-suite` and `make land-corpus` are manual truth runs, not landing gates. `make land-gate` judges a tree already merged; use `make verdict` for a merge decision.

**Hidden implementation.** The changed-path selection, changed-static stage, shards and obligation data are internal to the four commands, not separate user entry points: `scripts/impact.py`, `scripts/impact_frontend.py`, `scripts/static_changed.py`, `scripts/verify_shard.py`, `scripts/verify_changed.py` and `tools/test_visibility/` implement the selection and lake behind them. `pyproject.toml` `[tool.tdt.obligations]` is data read through `make verify-changed` (and its report and `ARGS=--plan` print selected/skipped obligations with matched paths and reasons); there is no separate obligation CLI or Make target. `make verify-fast` remains the whole-suite fallback inside `verify-changed` and `verify-full`.

Test traps: printed-page geometry tests are local-only because Linux and macOS line boxes differ (`frontend/playwright.config.ts`); composer goldens are exact and reviewed, never self-updating. Tests never spend the machine's matte models: the autouse isolation clears ambient `MATTE_*` variables, points `MATTE_MODEL_DIR` at an empty directory and restores the product tools file; a test that needs a model states its own fake or path. Database and schedule traps: [development databases](development-databases.md).

Setup: [development setup](development-setup.md) · [databases](development-databases.md) · [self-host and operators](../README.md#self-host-with-docker) · [test visibility lake](testing-visibility.md) · [script roles](../scripts/CONTEXT.md).
