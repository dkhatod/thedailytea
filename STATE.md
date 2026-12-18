# STATE — lane verify-changed-skip-blind-1-pass2

**Status: fixes + tests green locally; checks in progress (no merge, no push).**
Floor: origin/land/final5 @ 08386e4eb.
Worktree: /tmp/wt-vcsb1p2.
Brief: harness-local/agent-workflow/briefs/verify-changed-skip-blind-1-pass2.md.

## Closed so far
- Blocker: `scripts/skip_guard.py` `PRIVATE_MATERIAL_MARKERS` now enumerates the tree's private
  guard phrases (`saved day is not local`, `saved watching day is not local`, `real review
  bundle is not local`, `taste ledger is not local`, `owner has not exported an answer key`,
  `owner has not tapped a verdict`, `harness-local/ is not versioned`), narrows the bare
  `harness-local/` marker to concrete asset prefixes, and adds a tree-derived guard test in
  `scripts/tests/test_skip_guard.py` scanning all module-scope whole-file guards under
  `backend/tests` + `scripts`. Negative tests cover runtime/env/bare-directory reasons.
- Followup 1: `junit_refusal` joins `message` and child text so module-level env skips refuse;
  test added.
- Followup 3: observer-indeterminate exit 2 (single all-skipped DB file) now prints the named
  NOT MEASURED sentence (exit stays 2); real integration test added.
- Followup 4: `_audit_run` derives fallback expected files from observed rows so whole-file
  rule 3 applies on WHOLE_SUITE rows; parametrized test added.
- HOWTO-tooling paragraph updated.

## Checks
- Owning tests: 73 passed in 51.97 s (`test_skip_guard.py`, `test_verify_changed.py`,
  `test_verify_changed_selection.py`, `test_land_check.py`).
- Pending: verify-changed BASE=08386e4eb scoped, check_sizes --changed, static delta, seam,
  rederive at FINAL, tip-audit --require-tip, log-lint own.

## Next command
- `make verify-changed BASE=08386e4eb` then sizes/static/seam/rederive/tip-audit/log-lint;
  write worklog + final STATE; commit final sha; re-review requested.

## Last thing that worked
- Targeted new tests 17 passed; owning tests 73 passed.
