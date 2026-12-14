# Reach — which test files a change can reach, and which it cannot

`scripts/reach.py` answers one question before a lane spends 4 GB and 34 s on a suite:
**what does this diff reach, what can I skip, and what does the evidence not cover?** It reads the
shadow selector (`observe affected`), the coverage lake and the import graph; it does not run tests.

```sh
python scripts/reach.py --base origin/main            # three lists with counts
python scripts/reach.py --base origin/main --json     # the same, structured
python scripts/reach.py --base origin/main --explain backend/tests/test_walk.py
python scripts/reach.py --escapes                     # escape rate over recorded changes
python scripts/reach.py --global                      # the inputs that decide everything
make reach ARGS="--base origin/main"                  # the same, one alias
```

## The three lists partition every python test file

The universe is **every python test file on disk** (`git ls-files`, tracked or untracked), not the
lake's — a file no run has ever named still has to be accounted for. At the time of writing that is
643 files: 561 under `backend/`, 39 under `harness/tests/`, 43 under `scripts/tests/`. The 174
frontend `*.test.*` files come from a different producer (vitest) and are reported as one line.

- **selected** — the selector would run it. `reasons` are the selector's own strings
  (`import:<module>`, `direct:<src>:<lines>`, `neighbour:same-desk:<desk>`, `core:seam_checks:<prefix>`,
  `new-test:<file>`, `safety-valve:selection-too-broad`).
- **excluded** — it would be skipped, with **strength**:
  `proved` (the import graph was parsed and a usable coverage run decided the changed lines, and both
  declined) or `heuristic` (only the filename-desk hint declined — the honest reading of a cold or
  stale lake). A gate may skip the `proved` ones; it may not skip the `heuristic` ones yet.
- **unknown** — the reach cannot be decided from the evidence. Three causes, named per file:
  `never-recorded` (no lake run ever named a nodeid in it); `reachable:import-depth=2` (a changed
  module is one intermediate import away, which the selector's one-hop channel cannot see);
  `reachable:bare-import=<name>` (the file says `import static_delta` through a `sys.path` insert,
  and the selector maps the changed file to `scripts.static_delta`, so the pair looks unrelated —
  measured on `9e4ea688`, which touched only `scripts/static_delta.py`); and
  `global-input:<path>` (a changed conftest or pytest config reaches it). A false `excluded` is the
  worst answer this tool can give, so every doubtful case errs toward `unknown`.

`selected + excluded + unknown` equals the file count, and no file appears twice. The tool exits **4**
if that ever fails: a report that silently drops a file is the same lie class as a vacuous green.

## A global input is a gap, not a coarsening — measured, not assumed

The shadow selector **under-selects**, and this is the failure mode a selector must never have.
Measured on real commits against a 5,509-nodeid lake (`--global`):

| change touching | selected | universe | what a correct rule selects |
|---|---|---|---|
| `pyproject.toml` alone (`a5fba690`) | **57** | 5,517 | every nodeid the config collects (643 files) |
| root `conftest.py` alone (`2454bf0e`) | **57** | 5,517 | every nodeid in the repository |
| `backend/tests/conftest.py` + 5 files (`08dcc051`) | **66** | 5,526 | every nodeid under `backend/tests` (561 files) |

57 is exactly the always-core `[seam_checks]` set. The diff's own code file is invisible to the
selector: `.toml` fails `_is_code`, and a root `conftest.py` matches no desk. **Enabling this
selector in the gate today would silently skip almost everything for a config change**, so those
files are reported as `unknown` rather than as safe to skip.

## The escape rate, with its sample

`--escapes` replays every change the lake has outcomes for. Because `select_tests` reads the whole
lake regardless of cutoff (universe leakage — see [testing-visibility](testing-visibility.md) §4),
each replay runs against an **ephemeral as-of lake**: rows from before the change, plus that
change's own runs, scored by the same `record_selection` → `compute_escapes` pair the nightly uses.
Two views are built per change — the selection sees only what was known at the commit; the score
sees the outcomes — so the history channel cannot select the very failure it is meant to have missed.

An **escape** is a failing nodeid that the selection excluded. The denominator is nodeids, not files,
and only nodeids the selection could have named (one first seen in the change's own run is `unseen`,
not an escape). Measured 2026-12-13 on this machine:

- `--lake /tmp/budgetjudge/home/visibility.duckdb` (13 runs, 46,527 results, 5 sha): **4 changes
  scored, 7 excluded-and-failing nodeids, 7 escaped — 100 %**. One change (`90a26fee`) selected
  2,682/5,292 by the desk heuristic alone and hid nothing only because everything it excluded passed.
- `--lake ~/.cache/tdt-visibility/visibility.duckdb` (8 runs, 262 nodeids, 6 sha): 6 changes scored,
  **no** excluded-and-failing nodeid known at selection time — unmeasurable, and the tool says so
  and exits 2 rather than printing a 0 %.

Ten changes scored, four with a denominator. That is a sample, not a population: the escape rate is
`7/7` with a rule-of-three lower bound near 59 %. Read it as *"the selector is not safe to gate on
yet"*, which is the decision it exists to support.

## What the report cannot see

- `global-input:<path>` is a **rule**, not evidence: it says "a correct selector would run this",
  and it is checked only against the measured number in the table above. The proof that would
  settle it is named per input (`--global` prints it).
- A test that reaches the change only through the database, the corpus or a fixture side effect is
  `excluded`, not `unknown`, when its desk and imports both decline. That is what `heuristic`
  strength means; only `proved` covers the objective channels.
- The 174 vitest files are one line, not 174 verdicts: this selector's universe is pytest nodeids.
- A failing nodeid first seen in the change's own run is reported as `unseen`, not as an escape:
  no selection could have named it.

## Exit codes

`0` measured · `2` unmeasurable or usage (unknown base ref, no lake, empty sample, an `--explain`
target that is not a test file) — the repo's single meaning for 2 · `4` the partition contradicts
itself. `observe affected` exits 0 on an unknown base with the 57 always-core nodeids, which reads
as a clean selection; `reach` refuses.

## Cost

Measured on this repository, inside `memguard.sh 1200 180` with a warm lake:

| command | wall | peak |
|---|---|---|
| `--base <ref>` (643 files parsed once each, intermediate modules cached) | 1–3 s | 108 MB |
| `--global` (3 selections) | 2 s | 111 MB |
| `--escapes` (two as-of views per change) | 3 s | 146 MB |

A 22 MB / 0 s run means the module was not executed at all — the entry point test in
`scripts/tests/test_reach.py` exists because a mechanical split dropped `if __name__` once.

## Where to read what a green means

The selector's own contract, modes and honesty rules are
[testing-visibility](testing-visibility.md) §4. This page is about the *reach report* only; a
`reach` run that prints counts is evidence about selection, never evidence that the suite passed.
