# Lane note — the sentence, 11 → the number it really is

`lane/impact-honest` from `1592fa985` (`lane/impact-identity`), worktree `/tmp/wt-ih`.
Base for every "before" number below: `1592fa985`. Reviewer note:
`git show lane/rev-ii:evidence/reviews/impact-identity.md` (`24818e76e`).

## 1. The 11, reproduced and decomposed — it is 2 + 9, two different causes

An independent `ast` reverse index (`harness-local/agent-workflow/evidence/impact-honest/audit.py`:
files → every plausible dotted name → index; each import name resolved through it; each resolved
file expanded to its ancestor packages; no code shared with `selector_closure`) over all 50
`__init__.py` the graph scans, `fan_in()` vs the truth:

```
before: scope=all __init__.py inspected: 50  prints-the-sentence-but-consumer-exists: 3  agree: 47
  FALSE backend/app/onboarding/__init__.py  fan_in 0, 6 real importer(s): backend/app/onboarding/configured_defaults.py, …
  FALSE backend/app/schemas/__init__.py  fan_in 0, 19 real importer(s): backend/app/api/v1/appearance_prefs.py, …
  FALSE harness/__init__.py  fan_in 0, 95 real importer(s): conftest.py, harness/core/capacity.py, …
after:  scope=all __init__.py inspected: 50  prints-the-sentence-but-consumer-exists: 0  agree: 50
```

Three shapes, not one:

| shape | the spelling it lost | files | fixed |
|---|---|---|---|
| a subtree import executes every package above it | `from app.schemas.editions import FacetView` names `app.schemas.editions`, never `app.schemas` | `backend/app/schemas/__init__.py` (19), `backend/app/onboarding/__init__.py` (6), `harness/__init__.py` (95) | **yes** |
| the file is a `__init__.py` of a path root | `_module_of("harness/__init__.py")` stripped `harness/` and returned `""` → "module: none — not a python module" | `harness/__init__.py` | **yes** |
| the consumer is a loader, not an import | `importlib.util.spec_from_file_location(<folder>/<manifest.id>/__init__.py)` (`backend/app/plugins/host.py:63,105`); no import statement and no path constant names it | 8 shipped plugin packages + `backend/tests/fixtures/plugins/secretdemo/secretdemo/__init__.py` | **no — decision needed, §4** |

So the review's 11 = 2 (submodule loss) + 9 (path loader), and `backend/app/features/__init__.py`
was the 12th file that printed the sentence and was *honest*. The brief's "prove the 11 → 0 on the
same walk" is not reachable by an `ast` walk: 9 of the 11 have no import edge to find. What is
reachable, and proved: **2 printed sentences → 0, and 0 disagreements in 50.**

## 2. The fix (11 lines of production code)

`selector_closure.ModuleGraph._resolve`: after resolving the imports by name, add the package
`__init__.py` files above each resolved file (`_package_ancestors`). Runtime edges only — nothing
under `if TYPE_CHECKING:` executes, so typing-only edges stay name-only. `_resolve` is the single
place both directions read, so `fan_in` and `fan_out` cannot drift.
`selector_imports._module_of`: a sys.path root that is itself a package keeps its name.

Real tree, `uv run --no-project python scripts/impact.py` (no `.venv` in the worktree):

```
before  backend/app/schemas/__init__.py      → fan-in 0 / "nothing imports this; a change here cannot reach a consumer." / tests 0
after   backend/app/schemas/__init__.py      → fan-in 19 … / tests 27 reached through the import closure (depth ≤ 4):
before  backend/app/onboarding/__init__.py   → fan-in 0 / the sentence / tests 0
after   backend/app/onboarding/__init__.py   → fan-in 6 … / tests 4 reached
before  harness/__init__.py                  → module: none — not a python module, so the import graph cannot
after   harness/__init__.py                  → module: harness / fan-in 194 … / tests 110 reached
```

Red first, per shape, in `harness/tests/test_visibility_impact.py`
(`uv run --no-project --with pytest --with duckdb --with pytest-xdist python -m pytest
harness/tests/test_visibility_impact.py -q -c /dev/null`):

```
before fix: 2 failed, 1 passed   (test_a_submodule_import_is_an_importer_of_the_package_init,
                                  test_a_package_that_is_itself_a_sys_path_root_has_a_module_name)
after  fix: 18 passed            (15 old + 3 new; the third pins a module imported only by a test)
```

Honest wording that was **not** disturbed (same command, this tree):

```
$ … scripts/impact.py backend/tests/conftest.py
→ loaded implicitly by pytest for every test under backend/tests: pytest imports it itself, so a fan-in cannot exist.
$ … scripts/impact.py backend/app/curated
impact: is a directory: backend/app/curated (name a file inside it)          [exit 2]
$ … scripts/impact.py backend/tests/connect_support.py
fan-in 4: backend/tests/conftest.py, backend/tests/test_connections_db.py, …  tests 3 reached …   (no sentence)
```

## 3. The closure's loss, measured on this tree (60 files, `random.Random(7)`, 670 candidates)

```
                                   prefilter on          prefilter off
  before this fix (5759)               5759                  5759      <- the review's 0.0 %
  after  this fix (6440)               6440                  6440
  the missing package edge cost 681 selections = 10.6 % of the fixed answer
```

The review's `0.0 %` is true and it is **only about the prefilter**: its "true" side differs from
the lane by the prefilter alone, so it cannot see the edge its own §1 names. Both sides of that
sweep share `_resolve`.

## 4. Not fixed, and why: the 9 path-loaded plugin packages

```
$ … scripts/impact.py plugins/rss/rss/__init__.py
fan-in 0: —
→ nothing imports this; a change here cannot reach a consumer.
```

Their consumer is real: `backend/app/plugins/host.py:63` iterates the plugin folders and `:105`
`spec_from_file_location(module_name, init)` + `exec_module`. No import statement names them and
no string constant spells the path (`init = folder / manifest.id / "__init__.py"`), so an `ast`
graph cannot find the edge; it needs **data** ("this file is opened by a loader"), which changes
the graph's stated contract ("edges are static imports"). Options for the manager:
(a) a declared load-site edge in `ModuleGraph` — `plugins/*/*/__init__.py` (+ the test fixture
glob) imported by `backend/app/plugins/host.py`, ~10 lines, makes `fan-in 1` and `tests N` honest,
and the failure direction is safe (it can only under-state a deletion); (b) leave the graph alone
and keep naming the loader in the Limits footer (done: the doc now names `host.py:63,105` next to
"the plugin packages still print the sentence while a loader executes them at boot");
(c) drop the sentence for any file a loader could open — unbounded, rejected.
**Recommendation: (a)**, as its own small change with a fixture, because the sentence is the
deletion gate and nine shipped plugins read it every time an operator asks.

**Resolved** (15 Dec 2026, `lane/impact-loader`): (a) landed as **declared data**, not an edge —
`selector_closure.LOAD_SITES` holds one row per load site (loader, glob, the manifest the loader
requires beside the folder, the line) and `make impact` prints
`fan-in 1 (declared load site): backend/app/plugins/host.py — loaded by path (host.py:105
spec_from_file_location), not by an import` for all 9, with `fan_in` still empty. The row was checked
against `host.py`'s own `ast`: exactly one `spec_from_file_location`, path
`folder / manifest.id / "__init__.py"`, folder from `sorted(root.iterdir())` behind a `plugin.toml`
filter, `exec_module` — and the set the rule opens equals the set the rows claim, 9 to 9. The
sentence above is now false on this tree: 9 of 9 print the declared line, 0 print the sentence.

## 5. The `.venv` / `--no-project` check (the review's §6 was right)

```
$ cd /tmp/wt-rii && uv run --no-project python -c "import sys,pytest; print(sys.prefix, pytest.__file__)"
/private/tmp/wt-rii/.venv  /private/tmp/wt-rii/.venv/lib/python3.13/site-packages/pytest/__init__.py
$ du -sh /tmp/wt-rii/.venv   → 787M          # the review's 766 MB, grown
$ mkdir -p /tmp/ih/venvprobe && python3 -m venv .venv && cd there
$ uv run --no-project python -c "import sys;print(sys.prefix)"  → /private/tmp/ih/venvprobe/.venv
$ env -u VIRTUAL_ENV uv run --no-project python …               → /private/tmp/ih/venvprobe/.venv
$ cd /tmp/wt-ih (no .venv)   …                                   → /Users/dkat/.local/share/uv/python/cpython-3.13.15-…
$ uv run --no-project --with pytest python -c "import pytest;print(pytest.__file__)"
/Users/dkat/.cache/uv/archive-v0/OXEGJC2jDnnDc8a2/lib/python3.13/site-packages/pytest/__init__.py
```

So: `--no-project` does **not** stop uv from using a `.venv` in the cwd, `env -u VIRTUAL_ENV` does
not either, and this lane's numbers come from a genuinely minimal env (no `.venv` in `/tmp/wt-ih`;
pytest from uv's `--with` archive). `/tmp/wt-rii/.venv` and `/tmp/wt-ii` left untouched, so a
re-runner's numbers match.

## 6. Checks run

- `harness/tests/test_visibility_impact.py` 18 passed; `+ test_visibility_selector.py,
  test_visibility_honesty.py, test_seam_impact.py` → 63 passed, `-c /dev/null`, peak 118 MB.
- All `harness/tests/test_visibility*.py`: 472 passed, 10 failed — **the same 10 fail at
  `1592fa985`** in `/tmp/wt-ih-base` (route/home/progress/lake tests that need the `app` package;
  a minimal-env red, not this change).
- `ruff check` + `ruff format --check` clean on the four files.
- `python3 scripts/check_sizes.py`: 1897 files, 1661 budgets, 1 over budget, 31 over ceiling —
  identical at base (1/31), the impact test file went 561 → 549 because the fixture moved to
  `harness/tests/impact_fixture.py` (204) instead of growing to 699 of a 700 ceiling.

## 7. One thing in the review I think is wrong

§2's heading "the closure's 0.0 % — reproduced exactly, both sides" reads as *the closure loses
nothing*. It loses 10.6 % of its selections on the same 60-file sample to the very edge §1 tells
the next lane to add, and the reviewer never re-ran the sweep against its own proposed fix: the
instrument varies the prefilter only, so it is blind to the loss it had just described. The number
is right; the sentence around it is too strong.
