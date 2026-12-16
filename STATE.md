# STATE — lane/blind-selection-edges

**Base:** `9b6d5adb5` (`origin/land/final5` at lane start).
**HEAD:** see `git log -1`. **Unpushed.**

**Next command:**
    uv run python scripts/rederive.py
    uv run python scripts/tip_stamps.py --refresh   # only after the final clean commit
    make tip-audit ARGS=--require-tip
    uv run pytest scripts/tests/test_impact_base.py scripts/tests/test_verify_changed.py scripts/tests/test_blind_inventory.py scripts/tests/test_projection_census.py harness/tests/test_visibility_impact.py -q

**What changed.**
- `harness/bin/tdt_test_visibility/selector_closure.py`: `DataEdge`, `data_edges(root)`, `is_declared`
  — the one owner of reading `harness/harness.toml [[visibility.data_edges]]`.
- `scripts/impact.py` (685 lines): the `declared` rung (a changed data file or python writer matched by
  a declared row selects the row's tests), `Selection.data`, the blind fallback message names the file
  and both exits, and `blind_files`/`is_blind`/`declared_edge_problems` walk the selector's own graph.
- `scripts/verify_changed.py`: a declared data-only branch is not DOC_ONLY.
- `harness/harness.toml`: 20 `[[visibility.data_edges]]` rows (19 for blind-but-covered files + the
  census.json row); `harness/devx/` and `scripts/edition_reel/` added to `[visibility] path_roots`
  (4 false blinds: worklog_lint, edition_reel loop/pages/scenarios).
- `scripts/blind_pins.json`: 18 pinned blind files with reasons;
  `scripts/tests/test_blind_inventory.py` reds on a new blind file (names path + both exits), on a
  stale row, on a declared-but-missing test, and covers the declared rung / plan exit codes.
- The new guard tests live in `test_blind_inventory.py` so `test_impact_base.py` (pin 6) and
  `test_verify_changed.py` (pin 8) keep their sabotage-coverage pins; 43/43 guards still bit.

**Open question / handoff.**
- `scripts/tests/test_blind_inventory.py` is not in the sabotage catalogue's watch list (new file, no
  guard pattern names it); sabotage still 43/43 bit and strict-coverage has 0 UNCOVERED.
- Re-derive at the final clean commit (`scripts/rederive.py`) then refresh the four wall stamps only if
  an input moved (`tests/test_tip_audit.py` reds until then); tip-audit exact count at the tip.

**Checks at the final tree.** verify-changed BASE=9b6d5adb5 green (24 of 820, 334.9 s, 370 passed
1 skipped); static_delta PASS; check_sizes --changed 5 files 0 over; rederive all pins green;
tip-audit --require-tip 65/66 (the one red is the suite receipt, stale since the tree moved).
