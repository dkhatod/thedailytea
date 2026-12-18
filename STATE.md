# STATE — lane worklog-census-decouple-1

**Status: complete on branch `lane/worklog-census-decouple-1` (no merge, no push).**
Floor: origin/land/final5 @ 08386e4eb.
Worktree: /tmp/wt-wcd1.
Brief: harness-local/agent-workflow/briefs/worklog-census-decouple-1.md.

## What changed
- `evidence/projection/census.py::consumers` excludes `evidence/worklogs/` (and the already
  excluded mutable `STATE.md`) from the consumer buckets: a lane worklog is process metadata,
  never a record. Zero added lines (784/784 recorded budget).
- census.json re-derived: tip-audit records 121 -> 0 (total 174 -> 53), explain 36 -> 4
  (118 -> 86), selftest 25 -> 8 (91 -> 74), scorecard 13 -> 9 (47 -> 43); doc §6 mentions
  430 -> 256.
- Guard `scripts/tests/test_projection_census_consumers.py` (red-first pair: a probe worklog
  moves no census byte; a shipped evidence record, doc and test still count).
- docs/projection-layer-design.md §6 definition; docs/decisions.md entry;
  harness/harness.toml data_edges names the new test; evidence/context-map.json refreshed.

## Next command
- `make tip-audit ARGS=--require-tip` after the detached `make walls-refresh` at the final commit
  (harness.toml stales all four walls).

## Last thing that worked
- `git commit`: the lane worklog commit moved no census byte, no quote and no stamp digest.
