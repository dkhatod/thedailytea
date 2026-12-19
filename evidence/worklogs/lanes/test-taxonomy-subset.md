# lane/test-taxonomy-subset — the deletion queue stops naming a replacement that would not catch the break

**Base:** `b88af8a04` (`origin/land/final5`). **Branch:** `lane/test-taxonomy-subset` in `/tmp/wt-tts`.
**Reckoning:** ~35 min, 1 commit.

## Where I started, and the recon that paid

Read the FOLLOWUPS row `lane/prune-2 @ eb713b3e9` and prune-2's worklog, then read the committed
queue (`harness/report/test-taxonomy-queue.json`), the five committed kill maps, and
`scripts/test_value.py::_redundancy`. At the base the queue was **414 rows: 146 `redundant` +
268 `unproven`** — every `redundant` row was a `subset:` row (146, not 134: the 12 chain rows also
rest on the same generic mutants). The 134 non-chain rows are exactly the three groups prune-2
named: 79 layouts rows (generic `cmp@174`/`cmp@198`, 90/86 killers), 49 `picture_quality`
rows (`negate@213`, 57 killers), 6 `matte` rows (`cmp@204`, 9 killers). **The named replacements
do kill the same mutant** — that is why `mine < theirs` computed — so the brief's option 1 ("verify
the replacement actually kills the mutant") is already true and cannot fix the finding. The honest
defect is that a kill-set shadow over a generic mutant is not proof the replacement catches the
row's break. Price of checking this from the raw maps: ~2 min in Python, no probe.

## What changed (smallest honest tightening)

- A kill-set strict subset or equal kill-set with a **different body** is no longer `redundant`; it
  is `unproven` with `candidate replacement only: <nodeid> kills all N of its mutants... -- a
  kill-set shadow is a lead, not proof it catches the same break` in `unseen`.
- `redundant` now requires a **body twin**: identical canonical AST body (docstrings dropped;
  calls to module-level helpers replaced by the helper's own body digest, so prune-2's deleted
  helper-indirected pair would qualify) **and** identical kill-set, keeper chosen by known-and-lower
  cost. Implementation split out of the 692-line `test_value.py` into `scripts/test_redundancy.py`
  (166 lines) to respect the 700-line ceiling; `value_signals.py` returned to its 371-line budget.
- Committed queue re-derived at the tree: **414 rows = 0 redundant + 414 unproven**, weak_evidence
  200, cuts 414/214/83/19, 233 priced, collection 9 224 nodeids; **pin 414 → 414** (unchanged:
  both classes queue; the move is class honesty, not deletion). Live `test-value --report`:
  `redundant 0 · unproven 501 of 9 224`.
- Docs in the same commit: `docs/test-value.md` class definition, deletion-queue paragraph and
  twin caveat; `docs/test-taxonomy.md` queue line, class table and the prune-2 paragraph;
  `scripts/test_value.py`, `scripts/test_taxonomy.py` (docstring + PINNED reason),
  `scripts/test_taxonomy_report.py`, `scripts/value_report.py` wording.
- Re-derived pins: census `test_taxonomy.py` 642, `test_value.py` 674, `orphan_lines` 38 483;
  `docs/projection-layer-design.md` §3 rows; `scripts/reachable_pins.json` live 295 → 296;
  `test_script_cli_imports.py` EXPECTED 168 → 169 (new script).

## Tests (red first)

- `scripts/tests/test_test_value.py::test_a_shared_kill_is_never_unique_and_a_subset_kill_set_is_only_a_candidate`
  — real fixture with different bodies: subset row must be `unproven`, never `redundant`; the
  pre-change code returned `redundant` with `subset:`.
- `scripts/tests/test_test_value.py::test_two_tests_with_identical_bodies_and_the_same_kill_set_name_one_keeper`
  — honest body-identical twins still `redundant` and the reason says `identical body`.
- `scripts/tests/test_test_value.py::test_identical_bodies_reached_through_identical_helpers_are_body_twins`
  — helper-indirected twins still qualify.
- `scripts/tests/test_taxonomy.py::test_no_committed_row_claims_a_kill_set_subset_is_a_redundant_twin`
  — the real-data probe over the committed queue; failed on **146** `subset:` rows at the base,
  passes on the re-derived queue.
- Updated `scripts/tests/test_value_report.py` deletion-queue tests to the new rule (subset row is
  `unproven` with `replacement: none named`; the chain test now uses body-identical twins).

## Dead ends / could not find

- Brief option 1 (refuse `subset:` unless replacement kills the mutant) is vacuous: the subset
  relation is defined from the killer lists, so every `subset:` row already passes it. The real
  invariant is genericness of the shared mutant / different body, not membership.
- Kept equal-kill-set twins without a body check? No — 141 of 146 rows had an equal-kill-set peer
  (same generic mutants), so equality alone still relabels the 134 as `twin:`. Body identity is the
  smallest mechanical witness that separates them from prune-2's honest duplicates.
- Could not verify body identity for parametrised cases without risking false twins; they are
  deliberately skipped (a parametrised function's cases share a body by construction).
- Re-deriving the queue needed a collection in this worktree (183 s, 9 224 nodeids); `--lake` and
  `--memory` pointed at the shared main-checkout lake **read-only** (cost signal stayed present).

## Checks (at the committed tree unless noted)

- Owning tests (base + final): `pytest scripts/tests/test_taxonomy.py scripts/tests/test_test_value.py
  scripts/tests/test_value_report.py scripts/tests/test_script_cli_imports.py -q` → **69 passed**;
  `scripts/tests/test_projection_census.py` → **6 passed**.
- `make verify-changed BASE=b88af8a04` → **81 passed**.
- `scripts/static_delta.py --base b88af8a04` → **PASS** (ruff/format/pyrefly/sizes 0 introduced).
- `scripts/check_sizes.py --changed b88af8a04` → **0 over budget, 0 over ceiling** (9 changed).
- `scripts/rederive.py` at FINAL commit → see final commit message / report.
- `make tip-audit ARGS=--require-tip` at FINAL commit → see final commit message / report.

## Next lane, three lines

- The 146 rows are now honest `unproven` candidates; reading a body is still the only prune warrant
  the tool trusts, and the 134 generic-mutant rows still need a human read before any deletion.
- A new script in `scripts/` moves three pins (`EXPECTED` script count, `reachable_pins`, census
  orphan lines) — re-derive, never hand-bump except the docs §3 line-count rows.
- `--deletion-queue` shows `candidate replacement only:` in `unseen`, not as a replacement line;
  if owners want it on the replacement line, that is a small rendering change, not a rule change.

## Estimates

- Recollection in this worktree: **evidenced** 183.3 s / 9 224 nodeids (run).
- Queue regeneration + report: **evidenced** ~25 s wall (`test-taxonomy --queue`).
- Remaining generic-mutant read for a human owner: **unevidenced** ~30-60 min / 134 rows.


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
{"t": "2026-12-16T13:53:15-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "pytest scripts/tests/test_taxonomy.py scripts/tests/test_test_value.py scripts/tests/test_value_report.py scripts/tests/test_script_cli_imports.py -q", "why": "69 passed (Checks section of this log)"}
```
