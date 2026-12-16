# Lane `sabotage-strict` — the catalogue that proves guards bite was itself ungated

**Next step:** nothing in this lane; the manager reviews `make sabotage`'s new default
(`--strict-coverage`) and decides whether the knob-proof registry's seam is the right shape.

## The gaps, measured (before = `land/final5` at 9c616416a)

| measure | before | after |
| --- | --- | --- |
| `sabotage --list` entries | 16 | 26 |
| tonight's gates in the catalogue | 0 of 7 | 6 rows; `impact-base` proved through the same `select()` the `impact` row mutates |
| `--strict-coverage` callers (`git grep`) | none | `Makefile` (`make sabotage`) |
| exit with `--strict-coverage` | red on a stub (rule did not do it) | 0, 26/26 bit |
| guards · with a mutation · bit | not printed | `26 · 26 · 26` |
| instruments with a knob proof | not printed | `0/13` (printed, not claimed) |
| wall cost, full run | 32.3 s / 16 entries | **48.7 s / 26 entries** |

## What changed

* **`Entry.create`** (`scripts/sabotage.py`): a guard whose subject is a tree *shape* (a stray
  package under `backend/app/`, a module in the reserved `features/` seam) had no line to mutate,
  which is why two rows were `UNPROVABLE` stubs. The engine now writes the forbidden file for the
  length of the gate and unlinks it after, with the same hash-asserted restore. `UNPROVABLE` is
  empty, and `--strict-coverage` refuses a stub, so the stub cannot come back silently.
* **The four numbers** print on every run and in `--list`:
  `sabotage coverage: 26 guard(s) · 26 with a mutation · 26 bit · 0/13 instrument(s) with a knob
  proof`. The knob-proof half reads `KNOB_PROOFS` in `scripts/sabotage_catalogue.py` — empty, and
  the lane that owns those proofs (`briefs/knob-proofs.md`) is the one that fills it.
* **`--strict-coverage` has a caller**: `make sabotage` carries it, so nightly (which already runs
  that target in a detached worktree) requires proof for free — 48 s, not a new 48 s. `verify-fast`
  cannot take 48 s and was not touched.
* **`--selftest` grades the coverage rule on the exit code** (4 cases: strict/gap-named ×
  uncovered/unprovable stub). Measured red-first: with the pre-lane rule restored by hand the run
  says `strict-unprovable expected 1 got 0` (9/10); with the rule as shipped, 10/10.
* **Nine rows of 15 Dec** (`scripts/sabotage_catalogue_gates.py`), each with a mutation that must
  red it: `arch-guard-header-rename` (weaken the guard a meta-guard watches — the meta-guard's
  subject is another guard, so the defect is a weakened assertion, not a deleted one),
  `arch-layers-stray-package`, `arch-features-stray-module`, `doc-freshness-gone`,
  `docstring-phantom-target`, `impact-depth-boundary`, `verify-changed-fallback`, `card-currency`,
  `spawn-pin-outside-scripts`, `selftest-registry-row`. `impact-base` is the seventh gate the
  brief names and it has no row of its own on purpose: `make impact-base` and `make verify-changed`
  both call `impact.select()`, so the `verify-changed-fallback` and `impact-depth-boundary` rows
  mutate the one place both read. `impact-base`'s real failure shape tonight was a *number*
  ("attributed 0 of 15"), which is a knob proof, not a mutation.
* **One new test** the `impact` row needed: `scripts/tests/test_impact_base.py::test_the_documented_
  depth_is_the_boundary_and_one_edge_past_it_is_cap_hit`. Nothing pinned which side of the last
  edge a test sits on; a filter reading `<` instead of the shared bound would have dropped a test at
  exactly `MAX_TEST_DEPTH` with only a smaller selection to show for it.
* **Split, not raised**: `sabotage.py` (704 → 679), `sabotage_catalogue.py` (266 → 266),
  `sabotage_discovery.py` (92), `sabotage_selftest.py` (179), `sabotage_catalogue_gates.py` (253).

## Proof

* `make sabotage` → `26/26 guards bit (26 BITE)`, 26 files touched and restored, tree unchanged,
  48.7 s, exit 0, plus the coverage line above (memguard receipt: peak 238 MB, 48 s).
* One new row falsified by hand (`verify-changed-fallback`): the mutant
  `if not found.tests and not found.fallback:` makes
  `test_an_unattributable_change_runs_the_whole_suite_and_says_why` red with
  `At index 1 diff: ('make', 'tests FILES=') != ('make', 'verify-fast')` (exit 1); `git checkout`
  restores it (`git status` clean) and the same test passes (exit 0).
* `ruff check .` repo-wide: clean.

## Out of scope, named not fixed

* `harness/tests/test_primitive_duplication.py::test_no_file_under_scripts_gained_a_raw_runner` is
  red on this base (`scripts/tests/test_tool_inventory.py:147` runs a raw `subprocess.run` and no
  `GRANDFATHERED` row names it — both facts are in the base commit). That is why the catalogue's
  spawn-pin row mutates the outside-`scripts/` half of the same instrument.
* The classification census is red on this base, measured in a clean worktree at 9c616416a
  (`git coworktree add --detach /tmp/ss-base 9c616416a`, kept): the scoped selection
  `pytest scripts/tests -k "sabotage or impact or verify_changed or vocab or concepts or explain or
  card or sizes"` gives **8 failed at the base, 7 in this lane** — `test_explain*.py` (six make
  targets have no classification: `verify-changed`, `impact`, `impact-base`, `tier-census`,
  `vocabulary`, `denominator`, lane `inventory-reds`' half of `VALIDATION.md` I1) plus the stale
  concepts ledger, which this lane fixed. So no failure in that selection is this lane's, and one
  fewer ships.

## A job that was not this lane's

`j36 full-scripts-tests-mine` ran in `/tmp/wt-kp` (lane `knob-proofs`) and reported 21 failed of
1167 in `scripts/tests`; its redirect (`/tmp/kp-full-mine.log`) no longer exists, so the 21 names
cannot be read from here and are not this tree's. In this tree the same selection is 7 failed, all
pre-existing as measured above.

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
{"t": "2026-12-15T12:57:40-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make sabotage", "exit": 0, "why": "26/26 guards bit, tree unchanged, 48.7 s"}
```
