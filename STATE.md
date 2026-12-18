# STATE — lane verify-changed-skip-blind-1-pass2

**Status: complete on branch `lane/verify-changed-skip-blind-1-pass2` (no merge, no push).**
Floor: origin/land/final5 @ 08386e4eb.
Worktree: /tmp/wt-vcsb1p2.
Brief: harness-local/agent-workflow/briefs/verify-changed-skip-blind-1-pass2.md.
Code/pins/walls tip: fd65ba8ac (this final commit only updates worklog + STATE).

## Closed
- Blocker: `skip_guard.PRIVATE_MATERIAL_MARKERS` covers all five guards the review found
  (`saved day is not local`, `saved watching day is not local`, `real review bundle is not
  local`, `taste ledger is not local`, `the owner has not exported an answer key yet`) plus
  owner verdict / manager checkout / concrete `harness-local/` asset prefixes; bare
  `harness-local/` removed. `scripts/tests/test_skip_guard.py` scans the tree's 20
  module-scope whole-file guards (AST over backend/tests + scripts/**/tests) and fails for any
  unclassified guard; negative runtime/env tests included. Mutation A red 3 tests.
- Followup 1: `junit_refusal` joins message + child text; module-level env skip test red on
  mutation B.
- Followup 2: broad marker narrowed; negative bare-directory/env reasons are False; env skip
  mentioning harness-local/.env still refuses first.
- Followup 3: observer-indeterminate exit 2 for a single all-skipped DB file prints the named
  NOT MEASURED sentence (exit stays 2); real integration test red on mutation C.
- Followup 4: WHOLE_SUITE fallback `_audit_run` derives expected files from observed rows so
  whole-file rule 3 applies; parametrized test moved to `test_verify_changed_selection.py`
  (not a sabotage guard file; keeping it in `test_verify_changed.py` made sabotage 1 UNCOVERED)
  and red on mutation D.
- Projection census 501 lines, tip-audit census 176, scripts_inventory 264/501, HOWTO-tooling,
  worklog, walls refreshed (sabotage 64/64 BITE green, scenarios 49 green).

## Checks at the final tree (fd65ba8ac)
- Owning tests: 73 passed in 58.26 s (test_skip_guard.py, test_verify_changed.py,
  test_verify_changed_selection.py, test_land_check.py).
- `make verify-changed BASE=08386e4eb`: exit 0 green — 357 passed, 0 failed, 1 skipped in
  444.7 s (27 of 903 files selected).
- `check_sizes --changed 08386e4eb`: 8 changed files, 0 over budget, 0 over ceiling.
- `static_delta --base 08386e4eb`: PASS (0 introduced).
- seam: exit 0 (no seam touches detected).
- `rederive.py` at fd65ba8ac: clean (0 of 4 walls to re-read).
- `tip-audit --require-tip`: 86/87, 0/4 STALE; sole red = lander's stale
  `evidence/suite_green.json` receipt (runner must run `make land-suite` with TEST_DATABASE_URL).
- log-lint: own worklog 0 defects; whole-tree exit 1 is the pre-existing
  `verify-changed-plugin-edges-1.md` §10 red.
- Mutations A-D all red, restored; evidence in shared
  `harness-local/agent-workflow/evidence/lanes/verify-changed-skip-blind-1-pass2/`.

## Next command
- Reviewer re-review `verify-changed-skip-blind-1-pass2`; lander merges the branch and runs
  `make land-suite` at the merged tip with a disposable `TEST_DATABASE_URL` to refresh the
  suite receipt (the only tip-audit red).

## Last thing that worked
- Final verify-changed exit 0 green 357/0/1 in 444.7 s; owning 73 passed; rederive clean at
  fd65ba8ac; walls 0/4 stale.
