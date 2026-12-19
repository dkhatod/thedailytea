# lane impact-deletion-selects — base-tree namers for a deleted module

Started at `origin/land/final5` = `8ed86c438`, worktree `/tmp/wt-ids`, branch
`lane/impact-deletion-selects`. Goal: a commit that deletes a module **and** its importers (the
natural cleanup) must select the surviving files that named it at `base` — not fall back to the
whole suite.

## Brief correction (measured, not assumed)

- The brief names `scripts/selector_closure.py`; the file is
  `harness/bin/tdt_test_visibility/selector_closure.py` (687 lines at base, ceiling 700).
- The `impact.py` ladder is written twice: the module docstring's rung 1 sentence and
  `select()`'s rung 3 (`**deletion**`). Both were updated; with `scripts/impact.py` held at 689
  lines `evidence/projection/census.json` stayed byte-identical.

## The mechanism and its cost

`scripts/impact_deletion.py` (new, 131 lines): when `removed` is non-empty, one
`git show <base>:harness/harness.toml` reads the base `[visibility] path_roots`, then one
`git cat-file --batch` reads the base text of `touched` ∪ head-tree namers (every HEAD graph file
when the base layout differs). Each text is parsed by the new
`selector_closure.imports_from_text` — the same relative-import resolution `imports_split` uses —
and matched with `module_file_candidates` at the file's own roots, exactly as
`ModuleGraph.importers_naming` matches. Surviving namers seed `seeded` and the closure; the delta
from the head-tree namers adds the clause `deletion (K base-tree importer(s) named it)`. No deleted
python file → no git call (0 subprocesses). On the reconstructed deletion below: **1 `git show` +
1 `git cat-file --batch` (3 candidate texts)**, and `impact.py --base HEAD` took **2.409 s** vs
**2.445 s** at base (delta −0.036 s, inside noise; evidenced, 3 runs each not taken, one timed
pair).

`git cat-file --batch` was chosen after measuring reasons: `git show` per file costs ~16 ms
(300 files = 4.9 s), the batch reads all 1 912 base `.py` files (17.6 MB) in 0.272 s.

## Red → green, temp git repo fixture (`scripts/tests/test_impact_base.py`, 17 tests)

| case | test | base → lane |
|---|---|---|
| a | `…importer_dropped_the_import_selects_the_surviving_test` | RED fallback → GREEN `tests/test_mod.py`, rule `deletion (1 base-tree importer(s) named it)` |
| b | `…nobody_named_at_base_still_falls_back` | GREEN fallback (old sentence) |
| c | `…only_importer_was_deleted_with_it_falls_back` | GREEN fallback, deleted test never selected |
| d | `…does_not_widen_to_an_unrelated_surviving_test` | RED fallback → GREEN only `test_mod.py` |
| e | `…deleted_declared_data_file_still_selects_its_declared_test` | GREEN `declared` rung (`--diff-filter=ACMRD` intact) |
| f | `…reaches_the_tests_through_a_surviving_helper` | RED fallback → GREEN `test_helper.py` via closure, rule `deletion (1 base-tree importer(s) named it) + imports` |
| g | `…renamed_test_file_is_unknowable_and_falls_back` | GREEN fallback (rename not inferred; `route == WHOLE_SUITE`) |
| g2 | `…renamed_test_that_still_names_the_deleted_path_is_selected` | GREEN selected (statement still in tree) |

3 red tests at base (a, d, f) → 17 passed after. Red commit is `b9e086d24`.

## Real-repo measured proof (reconstructed on `8ed86c438`)

Scratch worktree at base and at lane tip, same edits: delete `scripts/toolbelt_card.py` +
`scripts/tests/test_toolbelt_card.py`, drop the import lines in `scripts/parameter_inputs.py`,
`scripts/tests/test_reader_floor.py`, `scripts/tests/test_tool_inventory.py` (router shape).

- BEFORE (`verify_changed.py --plan --base HEAD`): `plan: no test is attributable to these files
  — deletion: scripts/tests/test_toolbelt_card.py, scripts/toolbelt_card.py is gone and no import
  statement names it … the gate runs the whole suite instead: make verify-fast`.
- AFTER: `plan: 11 test file(s) against HEAD — one command, the one this gate runs: make tests
  FILES="…"`; `impact.py --base HEAD` line: `tests 11 selected of 822 test file(s) in the graph
  (by deletion (3 base-tree importer(s) named it) + imports + pytest (2 changed test file(s) run
  themselves); depth ≤ 4 dropped 0 file(s))`. `changed 3`, `removed 2`, closure 15.

## Dead ends and their price

- Aiming for `impact.py` at exactly 688 lines cost a doc edit and a revert: `ruff check --fix` put
  a blank line between the first-party import groups, landing on 689 lines, which is the number
  `census.json` and `docs/projection-layer-design.md` §3 already pin. ~2 min; net zero census churn.
- Rewriting `STATE.md` dropped its one tip audit (`ARGS=--require-tip`) mention, which census
  counts as a consumer doc (4 → 3) and reds the census doc test. Restored naturally in STATE.md.
- Adding 8 guards to `scripts/tests/test_impact_base.py` (a catalogue-named file, unproved pin 6)
  made the sabotage wall exit 1 with **1 UNCOVERED**. The wall's rule: a lane adding a guard
  writes its mutation. Wrote 8 rows in `scripts/sabotage_catalogue_gates.py` (47 → 55 guards,
  file 531 → 639/700 lines); each verified BITE with `sabotage.py --only` (~1.7 s each); full
  wall re-read 132.9 s → **55/55 BITE, exit 0**. The same `rederive.py` run re-read scenarios
  (8.1 s) and parameter-proofs (69.7 s) because `scenarios`' input set gained
  `scripts/impact_deletion.py` (census wall_inputs 119 → 120; sabotage inputs 37 → 38, doc re-quoted).

## Docs and pins

- `scripts/impact.py` docstrings (ladder + limits), `docs/testing-visibility.md` deletion-rung
  paragraph, `scripts/tests/test_impact_base.py` module docstring.
- `rederive.py` derived: `scripts/tests/test_script_cli_imports.py` EXPECTED 171 → 172,
  `scripts/reachable_pins.json` live 303 → 304, `evidence/projection/census.json` wall_inputs,
  `docs/concepts.md` (1447 single-consumer names, 1165 shared), `docs/projection-layer-design.md`
  §6 wall counts; the wall-stamp file (`scripts/` json) re-read at `a98a603b0`.
- Out of scope, reported: `scripts/impact_frontend.py::select` falls back on **any** frontend
  deletion (`frontend deletion: … is gone and the relation cannot say what still runs it`) — same
  gap class, not fixed.

## Checks (final tree)

- owning tests (8 files): 110 passed, 52.75 s; full selected run via `make verify-changed
  BASE=8ed86c438`: **410 passed, 1 skipped, 0 failed, 283 s**, selected 28 of 823 test files, green.
- `check_sizes.py --changed 8ed86c438`: 6 changed files, 0 over budget, 0 over ceiling
  (`selector_closure.py` 696/700, `impact.py` 689/700, `sabotage_catalogue_gates.py` 639/700).
- `static_delta.py --base 8ed86c438`: PASS, 0 introduced.
- `harness.py check --fail-on-seam --base 8ed86c438`: no seam touches detected.
- tip audit `--require-tip`: **77/78 pass, 1 red** = `evidence/suite_green.json` stale (the
  lander's; never run land-suite here); 0 of 4 walls stale.
- `make verify-docs BASE=8ed86c438`: seam ok; scrub red on 6 **pre-existing** home-path findings
  in other lanes' worklogs and `scripts/tests/test_arm_trace.py` (present at `8ed86c438`, none
  in this lane's files) — reported, not fixed.

## One deletion I believe in

The second owner is gone: `scripts/impact.py::_deletions` moved to
`scripts/impact_deletion.py::deletions`, so the deletion diff and its base-tree namers live in one
module. Next candidate: `scripts/impact_frontend.py`'s unconditional deletion fallback.

## Three lines for the next lane

1. A deletion change now costs one `git show` + one `git cat-file --batch` and 0 git calls when
   no `.py` is removed; a base `harness.toml` layout change widens candidates to every graph file.
2. Adding tests to a catalogue-named file (any file a sabotage entry quotes) reds the sabotage
   wall with `UNCOVERED` — write the mutation rows in the same commit and budget the wall re-read
   (~2–3 min).
3. `census.json` counts tracked worklog files that mention its four tool needles; keep prose
   natural or re-derive `consumers` + §6 rows together.

## Estimates

- Base-namer cost per deletion commit: **evidenced** (2 git calls, 3 texts, 2.409 s vs 2.445 s).
- Whole-suite (make verify-fast) avoided on the reconstructed commit: **evidenced by selection
  size** (11 test files vs make verify-fast's paper cost ~700 s, not run here); the land-suite
  cost saved is **unevidenced** (never run in a lane).
- Frontend deletion gap size: **unevidenced** (read in `if removed:` branch, not measured on a
  frontend deletion).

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
{"t": "2026-12-16T23:58:51-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make verify-docs BASE=8ed86c438", "why": "seam ok; scrub red on 6 pre-existing home-path findings in other lanes' worklogs and scripts/tests/test_arm_trace.py — reported, not fixed"}
```
