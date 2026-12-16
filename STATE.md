# STATE — lane/projection-doc-derived

- Base: `9b6d5adb5` (`origin/land/final5`), branch `lane/projection-doc-derived`, worktree `/tmp/wt-pdd`.
- Goal: kill the "census re-derived, `docs/projection-layer-design.md` rows left stale" class.
- Approach: (1) the doc quotes no census number — `evidence/projection/census.json` is the one home and
  the doc points at it; `test_projection_census.py` becomes a census-contract guard + doc-pointer lint,
  so it cannot red from a stale doc. (2) declared data edges in `harness/harness.toml` `[visibility]`
  (`[[visibility.data_edges]]`), read by `scripts/impact.py` as a new `data` rung + `Selection.data`.
- Next command: implement the edge red-first in `scripts/tests/test_impact_base.py`, then the doc/test rewrite.
- Last thing that worked: base green — `uv run pytest scripts/tests/test_projection_census.py -q` → 10 passed.
- Red proofs already captured at base:
  - proof 1: +1 comment line in `scripts/verify_commit.py` → `census.py` → 2 failed (doc §3 lines / §6 rows).
  - proof 2: `census.json` touched → `impact.py --base HEAD` → "changed 0 python file(s) … nothing was measured".
