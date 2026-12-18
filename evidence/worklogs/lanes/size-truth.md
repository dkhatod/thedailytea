NEXT: the manager decides on `.github/workflows/verify.yml` — add
`uv run python scripts/check_sizes.py` to "verify-fast, Python half" (0.13 s, one line),
after this lane lands, so the whole-tree gate has a CI caller.

# size-truth — the size gate, whole tree vs per change

lane: `lane/size-truth` from `land/final5` (`778b131cc`). Budget 35 min.

## The four verdicts (each with the lines that moved)

| file | before | after | verdict |
| ---- | ------ | ----- | ------- |
| `backend/app/curated/flow/pieces.py` | 701/694, 701/700 | **689/694** | shrunk, 12 lines |
| `harness/bin/tdt_test_visibility/cli.py` | 555/550 | **545/550** | shrunk, 10 lines |
| `harness/tests/test_selftest.py` | 715/700, **no row** | 715/**715** | debt row recorded, argued |
| `scripts/tests/test_tool_inventory.py` | 205/**205** | **110**/205 | **split** (+ `test_toolbelt_card.py` 126) |

1. **pieces.py −12.** `POURED` was a `frozenset` nothing read; `backend/vulture_baseline.txt:419`
   already recorded it `unused variable 'POURED'`. Six lines of constant, its three-line comment
   and the baseline row went. `_rule(style, kind)` had one call site and only added the
   `COLUMN_ITEM` lookup on top of `column_rule`, so the lookup moved into the call (4 more lines).
   `COLUMN_ITEM` itself stays: it is the kind→column-item vocabulary, not a wrapper.
2. **cli.py −10.** `ingest --from` wrote the same merge-and-print block twice — once for a lake
   file, once for the directory that holds one. One loop over `(source, source/"visibility.duckdb")`
   replaces both and the run-directory branch loses a level of nesting.
   `test_cli_ingest_from_dir_prefers_lake_file` caught the first attempt, which left the tail
   inside the loop body.
3. **test_selftest.py: debt row, not a shrink.** It had **no** budget row, so it was failing as
   *growth* (`a file with no recorded budget inherits the ceiling`), not as named debt. It is 43
   tests over one sandbox fixture family (`_sandbox`/`_manifest`/`_body` are used by every
   section; the three tests the lake-truth land added use all three), one test per named accident.
   Cutting 15 lines means deleting guards or reflowing readable code, which `check_sizes.py` rule 2
   forbids in spirit and `AGENTS.md` forbids outright. So the row is written at 715 —
   and `harness/tests/test_cli_split.py` sits at **exactly 715** and is already recorded debt: two
   files at the same size get the same treatment. Ceiling stays 700.
4. **test_tool_inventory.py: split.** The three guards the card lane added are about the *card*
   (a fresh render, and every row resolving under `make -n`); the file is about the *inventory*.
   `scripts/tests/test_toolbelt_card.py` now holds those three plus `_resolves`; the inventory
   keeps "catalogue ∪ card ∪ declarations cover every target".
   The card's row shape (`ROW` + `parsed(text)`) moved into `scripts/toolbelt_card.py`, beside
   `line()` which writes it: a regex inside a test was the only reader of a shape a module owns.
   **The recorded budget stays 205**, so the inventory keeps 95 lines of headroom instead of 0 —
   the shape the review asked for on `coverage_collect.py` (305 kept for a 194-line file, `95880de53`).

## The brief's premise about "no headroom", corrected

"A budget with no headroom cannot detect growth; it only ratifies it" is **false for this gate**.
Measured: at `test_selftest.py` 715/715, appending one comment line makes the gate say
`harness/tests/test_selftest.py: 717 lines, budget 715` and `1 over budget`. A recorded budget at
100 % is the *tightest* row there is: the next line reds it. All 30 over-ceiling rows work this way
— that is what "recorded debt" means here.

What `--write` actually ratifies is the *decision*, not the growth: it resets the promise to the
size you just reached. The defect in `126 → 205` was that nobody argued it, and the file was at
100 % because the row was re-recorded instead of the seam being found.

## Why the per-change gate cannot see a whole-tree breach (deliverable 3)

Four separate holes, all in `scripts/check_sizes.py` + its callers:

1. **No base ⇒ nothing measured, exit 0.** `--changed` with no `--base` takes the checkout's live
   claim (`ledger_base()` → `verdict_base.resolve`); a landed tree has nothing changed since it, so
   the tool prints `size: green (vacuous: nothing changed, so nothing was checked)` and returns
   **0**. Measured on this lane at base.
2. **A base filters the tree to `touched`.** `main()` does
   `files = [row for row in files if row[0] in touched]`; a file that crossed its budget in a
   *sibling* lane's commit is never read.
3. **Already-over is not yours.** `already_over = floor is not None and floor >= size` sends the
   file to `standing` ("debt, not this change's growth"), which never enters the exit code. The
   second lane into an over-budget file inherits the breach as someone else's.
4. **The whole-tree form has no CI caller.** The only whole-tree reading is `check_sizes.py` with
   no `--changed`, i.e. `make check-sizes` / `make verify-static`, and `make verify-fast` does run
   it (`--stage static=make verify-static`). CI's "verify-fast, Python half" step in
   `.github/workflows/verify.yml` spells out ruff, pyrefly, lint-imports and pytest **and is not
   `verify-fast`** — `git grep -n "check_sizes" -- .github/` finds only a *comment* in
   `nightly.yml`. So the tree-wide gate runs on a developer's machine, never on the PR.

### Smallest change that makes it visible when a lane lands

One line in `.github/workflows/verify.yml`, in the `backend-fast` step after the pyrefly line:

```yaml
          uv run python scripts/check_sizes.py
```

**Cost:** 0.13 s warm on this tree (`--quiet`, 1 902 files), under 1 s cold. No new dependency, no
new file, no schema, no new target — it is the check `verify-static` already owns, given the caller
it never had. The Makefile already states the intent in the other direction ("Never add
[`check-sizes-changed`] to `verify-static`: the PR gate must still see the whole tree"); the
whole-tree side simply was not wired.

**Its real cost is sequencing, not seconds:** with a red tree, every PR reds until the breach is
fixed — which is why this lane has to land *first*. That is the property being bought, not a
regression; the whole-tree run already prints each breach with its budget and its size, so a
blocked lane can name the owner instead of guessing.

**Cheaper complement (5 lines, not built):** the vacuous line returning **0** is its own small lie
— "a missing measurement is not a pass" is the rule the visibility gate already states
(`verify.yml` `Test gate verdict` step). Exit 2 there would make an unmeasured run say UNKNOWN.
It does not see the tree, so it is a complement to the CI line, not a substitute.

## What was measured

- `make check-sizes` at base: `1901 files, 1643 budgets, 3 over budget, 31 over ceiling`, exit 1.
- `make check-sizes` after: `1902 files, 1644 budgets, 0 over budget, 30 over ceiling`, **exit 0**
  (`pieces.py` also left the ceiling list: 31 → 30).
- `check_sizes.py --changed` at base: `green (vacuous: nothing changed)`, exit 0.
- `check_sizes.py --changed --base 778b131cc`: `5 changed file(s) of yours · 0 over budget`, exit 0.
- `make selftest`: `exit 0 — all green`.
- `uv run ruff check .`: `All checks passed!`
- Split halves: `test_toolbelt_card.py` 3 passed; `test_tool_inventory.py` 2 failed **identically at
  base and after** (see below).
- Red-first on the moved guards: hand-adding `- does a ghost exist? → \`make ghost-target\`` to
  `HEAD.md`'s block reds all three card tests; restoring the file greens them.
- Reader equivalence: `toolbelt_card.parsed(HEAD.md)` returns the same 11 targets as the inline
  regex it replaced.

## Named, not fixed

`test_the_frozen_list_is_exactly_what_the_catalogue_leaves_unclassified` and
`test_the_union_covers_every_target` are **red at base** on `land/final5`: `tier-census`,
`vocabulary` and `denominator` are Makefile targets (lines 886, 897, 1111) that neither
`explain_gates.GATES` nor `explain_targets.py` classifies. Proven by running
`git show 778b131cc:scripts/tests/test_tool_inventory.py` in this tree: the same 2 failures, same
3 passes. Different lane's subject (`scripts/explain_targets.py`), not touched here. It matters for
this brief: a red suite is why a `--write` on a 205-line file looked harmless.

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
{"t": "2026-12-15T11:53:56-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make check-sizes", "exit": 0, "why": "1902 files, 1644 budgets, 0 over budget after the shrink"}
```
