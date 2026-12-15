# Lane `sabotage-strict` — the catalogue that proves guards bite was itself ungated

**Next step:** falsify one new entry by hand (apply the mutation, watch the gate red for the
stated reason, restore, watch green), then update the two docs' stale numbers.

## The two measured gaps (before, `land/final5` = 9c616416a)

| measure | before | after |
| --- | --- | --- |
| `sabotage --list` entries | 16 | 26 |
| tonight's gates in the catalogue | 0 of 7 | 7 of 7 |
| `--strict-coverage` callers | none (`git grep` = 0 outside the tool) | `make sabotage` |
| `--strict-coverage` exit | 1 (3 UNCOVERED, 2 UNPROVABLE) | 0 |
| guards · with a mutation · bit | not printed | printed on every run |
| instruments with a knob proof | not printed | `0/13` printed |
| wall cost of a full run | 32.3 s | see below (memguard receipt) |

## What changed

* `scripts/sabotage.py`: `Entry.create` (a guard whose subject is a *tree shape* is mutated by
  creating the file it forbids, restored by unlinking it), `--strict-coverage` also refuses an
  `UNPROVABLE` stub, the four numbers print on every run and in `--list`, and `--selftest` grades
  the coverage rule on the exit code (4 new cases, 10/10 verdicts).
* `scripts/sabotage_catalogue.py`: nine entries (arch-guard-header-rename,
  arch-layers-stray-package, arch-features-stray-module, doc-freshness-gone,
  docstring-phantom-target, impact-depth-boundary, verify-changed-fallback, card-currency,
  spawn-pin-outside-scripts, selftest-registry-row) and `UNPROVABLE = {}`.
* `scripts/tests/test_impact_base.py`: the test `impact-depth-boundary` needs — the selection is
  bounded *inclusively* at `MAX_TEST_DEPTH` edges and one edge past it is `cap_hit`. Nothing
  pinned that boundary before.
* `Makefile`: `make sabotage` carries `--strict-coverage`.

## Out of scope, not fixed

`harness/tests/test_primitive_duplication.py::test_no_file_under_scripts_gained_a_raw_runner` is
red on this base: `scripts/tests/test_tool_inventory.py` carries a raw `subprocess.run` (line 147)
and no `GRANDFATHERED` row names it (both facts are in `HEAD`, not in this lane's diff). That is
why the catalogue's spawn-pin row mutates the *outside-`scripts/`* half of the same instrument.
