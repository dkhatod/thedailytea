# STATE — lane/blind-selection-edges

**Base:** `9b6d5adb5` (`origin/land/final5` at lane start).
**HEAD:** see `git log -1`. **Unpushed.**

**Next command:**
    uv run pytest scripts/tests/test_impact_base.py scripts/tests/test_verify_changed.py scripts/tests/test_blind_inventory.py scripts/tests/test_projection_census.py -q
    make verify-changed BASE=9b6d5adb5
    make check-sizes-changed BASE=9b6d5adb5
    make verify-static-delta BASE=9b6d5adb5
    uv run python scripts/rederive.py   # at the FINAL clean commit
    make tip-audit ARGS=--require-tip

**What changed.**
- `harness/bin/tdt_test_visibility/selector_closure.py`: `DataEdge`, `data_edges(root)`, `is_declared`
  — the one owner of reading `harness/harness.toml [[visibility.data_edges]]`.
- `scripts/impact.py`: the `declared` rung (a changed data file or python writer matched by a declared
  row selects the row's tests), the fallback message names the file and both exits, and
  `blind_files`/`is_blind`/`declared_edge_problems` walk the selector's own graph.
- `scripts/verify_changed.py`: `Selection.data` keeps a declared data-only branch out of DOC_ONLY.
- `harness/harness.toml`: 19 `[[visibility.data_edges]]` rows for the blind-but-covered files;
  `harness/devx/` and `scripts/edition_reel/` added to `[visibility] path_roots` (4 false blinds).
- `scripts/blind_pins.json`: 18 pinned blind files with reasons; `scripts/tests/test_blind_inventory.py`
  reds on a new blind file and on a stale row (list may only shrink).
- `scripts/tests/test_impact_base.py`, `scripts/tests/test_verify_changed.py`: red-first tests for the
  declared rung, the fallback message, the plan exit codes; new `test_blind_inventory.py` for the guard.

**Open question / handoff.**
- `docs/projection-layer-design.md` §3 line count for `scripts/impact.py` must move to the final line
  count after code freezes (test_projection_census checks it).
- Re-derive census/EXPECTED/reachable/report/stamps at the final clean commit.
