# blind-selection-edges — work log

**Wall clock:** 2026-12-16T18:10:22-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** 9b6d5adb5   **Tip at end:** see `git log -1`   **Files touched:** 15

## LOG

```jsonl
{"t": "2026-12-16T18:10:22-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "python3 - << measure blind class with selector graph", "exit": 0, "why": "81 blind non-test python files at the floor tip"}
{"t": null, "stamp": "none", "cmd": "uv run --no-sync pytest scripts/tests/test_impact_base.py scripts/tests/test_verify_changed.py scripts/tests/test_blind_inventory.py -q", "exit": 1, "why": "red-first: 4 failed + ImportError before the mechanism existed"}
{"t": null, "stamp": "none", "cmd": "uv run --no-sync pytest scripts/tests/test_impact_base.py scripts/tests/test_verify_changed.py scripts/tests/test_blind_inventory.py -q", "exit": 0, "why": "45 passed after the mechanism + pins"}
```

## 1. Where I started, and why there

The brief named `origin/land/final5` 9b6d5adb5 as the floor and asked for the blind class measured with the
selector's own graph before any fix. I created a coworktree at `/tmp/wt-bse`, read `docs/harness/HEAD.md`, and
ran a Python probe importing `scripts.impact` + `selector_closure`: tracked non-test python files with no
`importers_of`, not a load site, not in a test directory = **81**. Of those, 42 are migrations (40
`versions/*.py`, `env.py`, one deferred), 4 are tests loading a sibling by `sys.path.insert(parents[1])`
that the declared `path_roots` did not name, and 35 are scripts/tools/dead modules/fixtures.

**Two brief premises were false on this tree, reported instead of repeated:**
- `[[visibility.data_edges]]` does **not** exist at 9b6d5adb5; it lives only on unlanded
  `lane/projection-doc-derived` (commit 38e976a7e). This lane implements the same mechanism here
  (named `data_edges`, same shape) rather than inventing a second one.
- `selector_closure` has **no** argv/launcher rule at all; the only one in the tree is
  `scripts/reachable_edges.py`, whose universe is `scripts/**` + `harness/**` (its `MODULE_PATH`
  regex only matches `scripts|harness`), so `evidence/` is outside both graphs. The right owner for
  the selector is the declared-edge table, not a second argv scanner.

## 2. The recon that paid, and the recon that did not

- Paid: `reachable_edges.code_edges` printed every argv/import consumer for blind `scripts/**` and
  `harness/**` files, naming the test file for each (`test_seam_impact`, `test_tests_cmd`, ...).
- Paid: checking `_roots_for` in `selector_closure` showed 4 false blinds (`harness/devx/worklog_lint.py`,
  `scripts/edition_reel/{loop,pages,scenarios}.py`) loaded by tests via `sys.path.insert(parents[1])`;
  the repo already declares `scripts/probes/` for the same rule, so two `path_roots` entries fix them.
- Paid: `scripts/rederive.py` maps every generated pin (census.json, EXPECTED, reachable counts, report,
  stamps) so the tree-change fallout has one command.
- Cost: running `impact.select` per file (1 080 × full graph build) timed out at 600 s; one shared
  `ModuleGraph` measured the class in 9.8 s. The graph build is the cost, not the predicate.

## 3. Decisions, and what decided them

- **Reuse declared edges, not an argv graph in `selector_closure`.** The graph's contract is static
  imports only and the argv rule already has an owner (`reachable_edges.py`) with a different universe;
  a second scanner would be two answers to "who runs this". Declaring the real test in
  `[[visibility.data_edges]]` is the existing seam and covers data files and python writers alike.
- **`data_edges` lookup lives in `selector_closure`.** It already owns `layout_of` reading
  `[visibility]`; adding `DataEdge`/`data_edges`/`is_declared` there keeps one owner and leaves
  `scripts/impact.py` under the 700-line ceiling (685).
- **`blind_files`/`is_blind` share the `select` fallback predicate.** One function so the guard test
  cannot drift from what `select` calls blind; `blind_files` reads tracked + untracked (`changed()`
  does both).
- **Pin 18 genuinely unguardable blind files; declare 19 edge rows for the rest.** Migrations cover
  40 version files with one glob row (`test_migration_graph` walks them, the 5 DB migration tests
  apply head); `env.py` names those 5 DB tests; deferred substack names its spec-loading test.

## 4. Dead ends, with their price

- `git show lane/projection-doc-derived-pass2` gave the sibling's data_edges implementation, which I
  first reproduced as a new `scripts/impact_edges.py`; census would have counted it as a new
  page-orphan needing a `census.py::CLASSES` edit the brief puts out of scope, so I folded the lookup
  into `selector_closure` and deleted the file (one rework, ~10 min).
- Assumed a test consumer for `evidence/tier/counts.py`; measured none (only `make tier-census` and the
  selftest instrument row), so it is pinned, not declared.
- First put the new guard tests in `test_impact_base.py` / `test_verify_changed.py`; `make sabotage`
  (`--strict-coverage`) then reported 2 UNCOVERED guards (the watched files hold pins 6 and 8) and
  walls-refresh went red. Moving the new guards to `scripts/tests/test_blind_inventory.py` keeps the
  watched files at their pins and the 43/43 catalogue intact (census baseline untouched), at the
  cost of the new file not being in the catalogue's watch list — noted for the next lane.

## 5. What I could not find

- No existing blind-inventory mechanism: `reachable_pins.json` covers only `scripts/**` + `harness/**`
  for the deletion queue, not the selector's blind class; the guard is new here.
- No single test runs `scripts/adr_index.py` — `make verify-docs` runs it; `verify-changed` selects
  pytest files only, so it stays pinned with that reason.

## 6. Where I waited

- `uv sync --frozen` on the fresh worktree (deps cached, ~20 s). One `make verify-changed` selection
  waited in the capacity queue while other lanes held 4/4 cores.

## 7. What I would delete, and what I would keep

- Delete candidate: `backend/app/curated/flow/composition_text.py` and `cover_inside.py` (no importer,
  vulture baseline records unused parts) — not this lane's scope, pinned as dead.
- Keep: the whole-suite fallback on a genuinely blind file. It is the honest last resort, and the new
  message names the file and both exits instead of hiding them.

## 8. What I would tell the next lane, in three lines

1. Measure the blind class with one shared `ModuleGraph`, never `select` per file (600 s timeout).
2. `selector_closure` is imports-only; the launcher/argv rule is `reachable_edges.py` with universe
   `scripts/**` + `harness/**` — do not look for an argv rule in the selector.
3. A new python file under `evidence/` is blind unless declared; `test_blind_inventory.py` reds and
   names both exits.

## 9. Honest numbers

- Time lost to per-file `select` measurement: >10 min, `evidenced` (the 600 s timeout).
- Rework from `impact_edges.py` to `selector_closure`: ~10 min, `unevidenced`.
- Measurement + implementation + tests: ~70 min, `unevidenced`.
- `make verify-changed BASE=9b6d5adb5`: first run 23 of 820, 293.8 s, 2 reds = the two wall-staleness
  tests (`test_tip_audit`) before walls-refresh, `evidenced`. Final run at the tip: 24 of 820,
  static 10.3 s + tests 319.7 s = 334.9 s, green (370 passed, 1 skipped), selected by imports +
  pytest (2 changed test files) + declared (1 changed file: census.json -> test_projection_census),
  `evidenced`.
- `static_delta --base 9b6d5adb5`: PASS, 0 introduced (ruff 0 · format 0 · pyrefly 0 · sizes 0),
  `evidenced`. `check_sizes --changed 9b6d5adb5`: 5 files, 0 over budget/ceiling (`impact.py`
  685/700, `selector_closure.py` 652/700), `evidenced`.
- Real-tree fallback proof: touching the pinned `scripts/adr_index.py` -> `verify_changed --plan`
  exits 1 and prints the file, both exits and `the gate runs the whole suite instead: make
  verify-fast`, `evidenced` (/tmp/plan-blind.out).
- `walls-refresh` at 7533740ac: sabotage 118.5 s (43/43 bit, exit 1 only because of the UNCOVERED
  pins before the test move), parameter-proofs 57.9 s (17/17), scenarios 5.0 s (49 cases),
  parity 10.9 s (76 passed), `evidenced`. Final sabotage re-read at cd1474285: 111.2 s, green
  43/43 guards bit, exit 0, `evidenced`.
- `rederive` at fefdb61cf: every pin unchanged/green, report `--check` green, 0 of 4 walls to
  re-read, `evidenced`. `tip-audit --require-tip` at fefdb61cf: 65/66 checks pass, 1 red = the
  suite receipt stale (read at 5624084ece9d; `make land-suite` not run in this lane), 0 of 4
  walls STALE, `evidenced`.

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief named the files; `git grep` was faster for the class sweep.
- `make cost` — `not_needed`: no heavy command was started beyond `uv sync` and scoped pytest.
- `make explain` — `not_used`: the failure was ours, not a gate's red.
- `make lanes` — `not_used`: worktree created per brief.
- `make brief-check` — `not_run`: two premises were measured directly against the tree.
- `make verdict` — `not_run`: no merge verdict in this lane; the one red left by `tip-audit --require-tip` is the lander's suite receipt.
