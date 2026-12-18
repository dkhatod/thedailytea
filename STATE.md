# STATE — lane verify-changed-skip-blind-1-pass2

**Status: fixes + tests + worklog committed; wall refresh and final checks next (no merge, no push).**
Floor: origin/land/final5 @ 08386e4eb.
Worktree: /tmp/wt-vcsb1p2.
Brief: harness-local/agent-workflow/briefs/verify-changed-skip-blind-1-pass2.md.
Base branch: lane/verify-changed-skip-blind-1 @ cff76db41.

## Closed
- Blocker: `skip_guard.PRIVATE_MATERIAL_MARKERS` now covers the 5 tree guards the review found
  (`saved day is not local`, `saved watching day is not local`, `real review bundle is not
  local`, `taste ledger is not local`, `owner has not exported an answer key`) plus owner
  verdict / manager checkout / concrete `harness-local/` asset prefixes; bare `harness-local/`
  removed. `test_skip_guard.py` scans the tree's 20 module-scope whole-file guards (AST over
  backend/tests + scripts/**/tests) and fails for any unclassified guard; negative runtime/env
  reasons tested. Mutation A (drop a marker) red 3 tests.
- Followup 1: `junit_refusal` joins `message` + child text (module-level skip shape); test red
  on mutation B.
- Followup 2: broad `harness-local/` marker narrowed; negatives `postgres not reachable
  (harness-local/)` and `the corpus in harness-local/ is missing (real env problem?)` are False;
  env skip mentioning harness-local/.env still refuses first.
- Followup 3: observer-indeterminate exit 2 on a single all-skipped DB file prints the named
  NOT MEASURED sentence (exit stays 2); real integration test red on mutation C.
- Followup 4: WHOLE_SUITE fallback `_audit_run` uses observed rows as expected files so rule 3
  applies; parametrized test red on mutation D.
- Projection census regenerated 486->501 (doc row updated); rederive inventory update
  skip_guard 264 / verify_changed 501; HOWTO-tooling updated; worklog written.

## Checks so far
- Owning tests: 73 passed in 51.97 s (test_skip_guard.py, test_verify_changed.py,
  test_verify_changed_selection.py, test_land_check.py).
- Targeted new tests 17 passed; mutations A-D all red, restored.
- static_delta --base 08386e4eb: PASS (0 introduced); check_sizes --changed: 0 over budget;
  seam: exit 0 (no seam touches); log-lint: own log 0 red (whole-tree exit 1 pre-existing
  verify-changed-plugin-edges-1.md §10).
- Pending: walls-refresh (sabotage + scenarios stale), final verify-changed BASE=08386e4eb,
  rederive/stamps at final commit, tip-audit --require-tip, final log-lint/STATE.

## Next command
- `make walls-refresh` (tree must be clean), commit tip_stamps, then
  `make verify-changed BASE=08386e4eb`, `make tip-audit ARGS=--require-tip`,
  `uv run python scripts/rederive.py`, final STATE/worklog commit.

## Last thing that worked
- log-lint own green after adding the opening `lane start` row; mutation A-D restored clean.
