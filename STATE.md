# STATE — lane/view-failures

**Next command:** re-run `census.py`, update the §3 view row and §6 tip-audit consumer row in
`docs/projection-layer-design.md` to the new counts, then `walls-refresh`, the walls audit with
`--require-tip`, ruff/format/pyrefly and `check_sizes --changed origin/land/final5`.

**Open question:** none blocking — `view failures --full` is byte-identical to `scripts/escapes.py`
(7056 B, cmp clean, exit 0); the temp-copy corrupt-ledger probe matches `escapes.py --root`'s
exit 2 in brief/full/json/map.

**Last thing that worked:** `pytest scripts/tests/test_view_failures.py scripts/tests/test_view.py
scripts/tests/test_projection_census.py scripts/tests/test_script_cli_imports.py -q` → 48 passed,
1 skipped (dirty wall baseline), 1 failed only on stale `census.json`.
