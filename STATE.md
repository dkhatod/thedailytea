# STATE — lane/blind-selection-edges-pass2

**Base:** `c03c72fec` (`lane/blind-selection-edges`), merged with `origin/land/final5` = `0aab0be8e`.
**HEAD:** see `git log -1`. **Unpushed.**

**What changed (review blockers + followups).**
- `harness/harness.toml`: all 20 `[[visibility.data_edges]]` rows audited. Added the named readers:
  `scripts/tests/test_view.py` to census.json; `harness/tests/test_primitive_duplication.py` to
  setup.py, seam_impact.py and every other python row it AST-counts; `test_retention.py` +
  `test_test_database_head_guard.py` to versions/*.py; `test_migrate.py` +
  `test_test_database_head_guard.py` to env.py. Global readers (`test_primitive_duplication.py`,
  `test_named_paths.py`, `test_script_cli_imports.py`) joined every row they scan.
- `scripts/impact.py` (689/700): `changed_data()` diffs with `--diff-filter=ACMRD` so a deleted
  declared data file selects its declared tests (no DOC_ONLY silent green); `declared_edge_problems`
  prepends `selector_closure.data_edge_problems` shape problems.
- `harness/bin/tdt_test_visibility/selector_closure.py` (687/700): `data_edge_problems()` validates
  non-table rows, non-string glob, non-list tests, non-string why instead of skipping them silently.
- `scripts/tests/test_blind_inventory.py`: `BLIND_PINNED = 18` ceiling (reason row + `pinned 19`
  reds), deletion-selection guard, malformed-row guard; 14 guards.
- `scripts/sabotage_catalogue.py` / `_gates.py` / `sabotage_discovery.py`: the guard file is now in
  `GUARD_GLOBS`, with 4 mutations (unpinned file, deleted data edge, malformed row, pin ratchet) and
  `UNPROVED_IN_FILE` pin 10; coverage 47 guard(s) · 47 with a mutation.
- Merge of `origin/land/final5` resolved by re-deriving census/doc counts; report page and wall
  stamps refreshed on the clean tip.

**Checks.** see the final commit receipt / this lane's report.
