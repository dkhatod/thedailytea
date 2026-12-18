# STATE — lane worklog-census-decouple-1

**Status: in progress on branch `lane/worklog-census-decouple-1` (no merge, no push).**
Floor: origin/land/final5 @ 08386e4eb.
Worktree: /tmp/wt-wcd1.
Brief: harness-local/agent-workflow/briefs/worklog-census-decouple-1.md.

## What changed
- `evidence/projection/census.py::consumers` excludes `evidence/worklogs/` (and the already
  excluded mutable `STATE.md`) from the consumer buckets, so a lane worklog is process
  metadata, never a record. Zero added lines (budget 784/784).
- census.json re-derived: tip-audit records 121 -> 0 (total 174 -> 53), explain 36 -> 4
  (118 -> 86), selftest 25 -> 8 (91 -> 74), scorecard 13 -> 9 (47 -> 43).
- New guard `scripts/tests/test_projection_census_consumers.py` (red-first, pair: worklog moves
  no census byte; a real evidence record + doc + test still count).
- docs/projection-layer-design.md §6 states the record definition; docs/decisions.md entry.
- harness/harness.toml data_edges names the new test; evidence/context-map.json refreshed
  (also picks up 10 data_edges rows the floor map was missing).

## Next command
- Commit, then `uv run python scripts/rederive.py` at the final commit (report + one sabotage
  wall re-read, detached), commit stamps, `make tip-audit ARGS=--require-tip`.

## Last thing that worked
- census.py runs clean; census.json stable across a re-run; context_map --check green.
