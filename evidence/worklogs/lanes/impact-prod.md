# impact-prod — the impact gate on real commits

Lane `lane/impact-prod` from `d63e5323d`. Deliverable: the attributable rate, not the prose.

## Baseline: reproduced, and one premise in the brief is wrong

`make impact FILE=harness/tests/impact_fixture.py` at `d63e5323d` printed, reproduced today:

```
fan-in 0: —
→ nothing imports this; a change here cannot reach a consumer.
tests 0 reached through the import closure (depth ≤ 4):
```

Two test modules import it (`sys.path.insert(0, str(HERE)); from impact_fixture import …`), and a
change there reddened 8 tests.

**What did not reproduce:** the brief's "3 × `deletion: scripts/morning_review/… is gone`". Across the
30 commits, `git diff --name-status <sha>~1 <sha> -- '*.py' | grep -c '^D'` sums to **0**: no commit in
this window deletes a python file. A per-commit `sha~1` diff cannot produce a deletion row in this
window at all, so the 3 rows came from a different measurement (a whole-branch diff). R2 is therefore
falsifier-only on this window and is built and proved on a temp repo, not on real commits.

**What the brief's cause list missed, and it is the biggest number:** 20 of the 30 commits sit in trees
whose `harness/harness.toml` has no `[visibility]` table (the declaration landed at `4e2ffb097`).
`_python_files` always globs root-level `*.py`, so the graph holds 1 file and 0 tests there, and
`select()`'s "no importer" branch fired *before* any count: those 20 read "nothing imports this" about
every changed file. The cause table below is grouped by the true cause, which the after-tool now names.

## The 30-commit rate, before and after

Window: the 30 most recent commits of `land/final5` (`cae460a17`..`d261bab81`). Attribution is the
predicate `verify-changed` uses to take the scoped path: no fallback **and** at least one test selected.

**(A) the brief's command, at each commit's own tree** — `uv run python scripts/impact.py
--root /tmp/wt-sweep --base <sha>~1`, tree checked out at `<sha>`:

| | attributable | no importer | no layout (tree predates the declaration) | no python change | tests 0 selected |
|---|---|---|---|---|---|
| before (`d63e5323d`) | **1 / 30** | 19 | (0 — these 20 were mislabelled "no importer") | 4 | 6 |
| after (`lane/impact-prod`) | **6 / 30** | 0 | 20 | 4 | 0 |

Its ceiling is 6 of 30: the 20 no-layout trees cannot be attributed by *any* rule (the graph has no
file), and 4 commits changed no python. **Of the 6 commits that can be attributed, 1 → 6.**

**(B) the gate's own property** — each commit's python change set
(`git diff --name-status <sha>~1 <sha>`) asked against *today's* graph, so the tree's age is not
measured. Same input for both tools:

| | attributable | no importer | tests 0 selected | no python change |
|---|---|---|---|---|
| before | **16 / 30** | 4 | 6 | 4 |
| after | **26 / 30** | 0 | 0 | 4 |

26 of the 30 are attributable and the 4 misses are commits with **no python change at all** — nothing
to select, correctly not a pass. So: **26 of 26 commits that changed python are attributable.**

`make verify-changed BASE=d63e5323d` on this lane's own branch: 12 of 754 test files selected
(`imports + pytest (3 changed test file(s) run themselves)`), 176 tests, green, 33.2 s — the same
shape of commit that fell back at `d63e5323d`.

## Reproduce the two tables

```sh
git coworktree add --detach /tmp/wt-sweep cae460a17        # the window's tip, one scratch tree
# (A) the brief's command at each commit's own tree, by tool at <ref>:
uv run python harness-local/agent-workflow/evidence/impact-prod/sweep.py     before <tool>/scripts/impact.py 30      # after: <tool> = this lane; before: d63e5323d's copy
# (B) the same change sets against today's graph: sweepC.py <label> <tool dir> 30
```
The rig is kept beside this log (`sweep.py` = A, `sweepC.py` = B, `depthcensus.py`, `residual.py`) and the
results are `/tmp/ip-sweep-*.tsv` / `/tmp/ip-sweepC-*.tsv`; the before tool is
`git show d63e5323d:scripts/impact.py` beside `harness/bin/tdt_test_visibility/` from the same ref.
All of it is removable; nothing outside `evidence/` is a deliverable.

## The three rules and their falsifiers

Each falsifier failed first (`820cb95fa`, 12 red) on a real `git init` checkout.

- **R1 — pytest-loaded modules are attributable.** A `conftest.py` selects every test under it; a
  changed test file selects itself; a helper a test imports from its own directory is a *real edge*
  (`ModuleGraph._roots_for` adds the importing file's directory, python's own rule: `sys.path[0]`, and
  pytest prepends a test file's directory), so `impact_fixture.py` is fan-in 3 / tests 3 instead of the
  false sentence; a helper no test names selects its directory's tests and says so.
  Falsifier: `harness/tests/test_visibility_attribution.py::test_a_conftest_selects_every_test_under_it`
  and `::test_a_helper_a_test_loads_from_its_own_directory_names_that_test` — both tests named, no
  sentence, no fallback.
- **R2 — a deletion is attributable.** `ModuleGraph.importers_naming` reads the import statements
  that named the deleted path (an edge that is gone cannot be walked, the statement that named it is
  still in the tree) and the tests reaching those importers are selected.
  Falsifier: `a.py → b.py → test_b.py`, delete `b.py` → `test_b.py` selected, fallback empty
  (two tests: the harness module and `scripts/tests/test_impact_base.py`).
- **R3 — the cap's cost is visible.** The verdict line now reads
  `tests 12 selected of 754 test file(s) in the graph (by imports + pytest (…); depth ≤ 4 dropped 0
  file(s))`, the dropped files are listed, and `verify-changed`'s receipt carries `· depth ≤ 4 dropped
  N file(s)`. Measured cap: a forward walk from all 753 test files found **3 of 1 752 files reachable
  only beyond 4 edges**, so the cap costs those three and a cap of 5 buys nothing else measured.

The blind set is checked *last* and before any return: one attributed file plus one file nothing
reaches is still a fallback, never half a selection (the defect this gate exists to avoid).

## The rate this tool can reach, and why

**Every commit whose change includes python, in a tree that declares its layout: 26 of 26 here.**
What still falls back, measured over all 1 753 files of this checkout (one file changed alone):

- 1 688 / 1 753 files are attributable (96.3 %);
- 56 have no static importer and sit outside a test directory, and 9 are declared load sites;
- of those 65, **42 are `backend/migrations/*`** — alembic executes them by path, which is exactly
  what `selector_closure.LOAD_SITES` exists to declare; 14 are entry points run by path
  (`__main__.py`, one-off scripts, `harness/bin/harness.py`).

So the next 3 points of rate are one declared row (`backend/migrations/versions/*.py` → `migrations/env.py`),
not a new rule. This lane does not add it: a declaration is data a human reviews, and declaring it here
would ship a claim whose loader line nobody checked.

## Costs and limits

- `ruff check .` green (1 error fixed: import order in the new test module). `ruff format --check .`:
  1 pre-existing unformatted file, `harness/tests/test_primitive_duplication.py`, not this lane's.
- `make verify-static FILES=<6 changed files>` green (scoped). `make verify-static-changed BASE=…` says
  "no python changed" because it diffs against `HEAD` and this lane commits as it goes.
- `check_sizes --base land/final5`: 0 over budget; 30 over ceiling are recorded debt, none of them mine.
- `pyrefly` on `harness/tests/*` errors on the `sys.path` sibling imports — pre-existing, proved at
  `cae460a17` (`pyrefly check harness/tests/test_visibility_load_sites.py` → 1 error). The new module
  names the two ignores so the scoped gate is green.
- Tests run: 219 in 35 s (`make tests FILES=` over the 16 modules this change reaches, including
  `test_vocab.py` and `test_toolbelt_card.py`), plus the 23 falsifiers red-first at `820cb95fa`.
- Self-review found **two** real defects in my own work, both the same root: a *deletion-only*
  branch has `changed == ()`, because the ACMR diff cannot see a removal. `report_base` printed
  "nothing was measured" over a selection it had just made, and `verify_changed` took its doc-only
  short-circuit and printed a **green with nothing run** — the one shape of this gate that reports a
  pass it did not earn. Both fixed with red-first guards
  (`test_a_deletion_only_branch_prints_its_selection`,
  `test_a_deletion_only_branch_runs_its_selection`), each proved to fail on the old condition and
  pass on the new.
- Selection cost on this branch's 6 changed files: 1.95 s wall, no new network or DB read.
- `make impact FILE=` on three real files: `harness/tests/impact_fixture.py` (fan-in 3, tests 3),
  `scripts/vocab.py` (fan-in 1, tests 1), `backend/app/curated/flow/pieces.py` (fan-in 58, tests 249).

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-15T12:57:41-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=d63e5323d", "exit": 0, "why": "12 of 754 files selected, 176 tests green in 33.2 s"}
```
