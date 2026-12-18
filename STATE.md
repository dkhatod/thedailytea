# STATE — lane worklog-census-decouple-1

**Status: complete on branch `lane/worklog-census-decouple-1` (no merge, no push).**
Floor: origin/land/final5 @ 08386e4eb.
Worktree: /tmp/wt-wcd1.
Brief: harness-local/agent-workflow/briefs/worklog-census-decouple-1.md.

## What changed
- `evidence/projection/census.py::consumers` excludes `evidence/worklogs/` (and the already
  excluded mutable `STATE.md`) from the consumer buckets: a lane worklog is process metadata,
  never a record. Zero added lines (784/784 recorded budget).
- census.json re-derived (08386e4eb -> 2221cf15d): tip-audit records 121 -> 1, total 174 -> 56;
  explain 36 -> 4 (118 -> 86); selftest 25 -> 8 (91 -> 75); scorecard 13 -> 9 (47 -> 44); doc §6
  mentions 430 -> 261.
- Guard `scripts/tests/test_projection_census_consumers.py` (red-first pair: a probe worklog moves
  no census byte; a shipped evidence record, doc and test still count).
- docs/projection-layer-design.md §6 definition; docs/decisions.md entry;
  harness/harness.toml data_edges names the new test; evidence/context-map.json refreshed.
- scripts/tip_stamps.json: all 4 walls re-read green at 2221cf15d (230.3 s, detached).

## Checks
- verify-changed BASE=08386e4eb green (6 test files, 55 passed, 1 skipped, 141.6 s).
- check_sizes --changed 08386e4eb: 0 over budget (census.py 784 = named debt).
- static_delta --base 08386e4eb PASS; seam check exit 0; log-lint own green.
- rederive at the final commit: every pin matches, 0 walls to re-read.

## Next command
- Lander: merge `lane/worklog-census-decouple-1`; nothing else to refresh.

## Last thing that worked
- The lane worklog commit (dd02dbb09) moved no census byte, no quote, no stamp digest.
