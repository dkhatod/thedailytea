# STATE — lane verify-changed-skip-blind-1

**Status: implementing rot #9 (skip-blind verify-changed gate); checks pending.**
Floor: origin/land/final5 @ 08386e4eb.
Worktree: /tmp/wt-vcsb1.
Brief: harness-local/agent-workflow/briefs/verify-changed-skip-blind-1.md.

## Done so far
- Rule owner `scripts/skip_guard.py`: env-named skip -> refusal; whole-file skip unless
  private-material marker -> refusal; xfail ignored; selected file with no rows -> refusal;
  junit reader for land-suite.
- `scripts/verify_changed.py` reads the observed run's lake `test_results` rows, prints
  passed/failed/skipped in the receipt, exits 2 NOT MEASURED naming file+reason+env.
- `scripts/land_check.py`: owner-tests summary names the refusal; land-suite refuses a junit
  skip naming a required env var.
- Red-first proofs added in `scripts/tests/test_verify_changed_selection.py` and
  `scripts/tests/test_skip_guard.py`, land_check proofs in `scripts/tests/test_land_check.py`.
- `docs/harness/HOWTO-tooling.md` section states the rule.

## Next command
- Commit, run real `make verify-changed BASE=08386e4eb` without and with TEST_DATABASE_URL,
  owning tests, sizes, static delta, seam, rederive at final commit, tip-audit, log-lint.

## Last thing that worked
- skip_guard 10 passed; test_verify_changed 24 passed; test_verify_changed_selection 9 passed;
  land_check + skip_guard 33 passed (all without TEST_DATABASE_URL).
