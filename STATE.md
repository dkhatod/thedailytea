# STATE — lane verify-changed-skip-blind-1

**Status: complete on branch `lane/verify-changed-skip-blind-1` (no merge, no push).**
Floor: origin/land/final5 @ 08386e4eb.
Worktree: /tmp/wt-vcsb1.
Brief: harness-local/agent-workflow/briefs/verify-changed-skip-blind-1.md.

## Rot #9 closed
- `scripts/skip_guard.py` owns the rule: env-named skip (TEST_DATABASE_URL/`DATABASE_URL`-style)
  refuses; whole-file skip refuses unless every reason is a private-material guard (allowlist
  includes fresh-clone-corpus-red-1's `the private material/corpus is not here`, `corpus has no
  day`, `showcase definition/corpus day is not here` and the tree's corpus phrases); xfail is
  ignored; a selected file with no rows refuses; partial non-env/non-private skips are counted.
- `scripts/verify_changed.py` reads the observed run's lake `test_results` rows via the run-id
  pointer, prints `passed, failed, skipped` in the receipt, exits 2 NOT MEASURED naming file(s),
  reason and env var; `skips not measured` when no observed run exists (fake runner, frontend).
- `scripts/land_check.py`: owner-tests summary shows the NOT MEASURED refusal; land-suite
  refuses (exit 2, no receipt) on junit `<skipped message>` naming a required env var.
- `docs/harness/HOWTO-tooling.md` section states the rule and the private-material distinction.

## Checks at the final tree
- Rule proof on real `backend/tests/test_edition_api.py` + `test_skip_guard.py`, no
  TEST_DATABASE_URL: BEFORE exit 0 green (10 passed / 19 skipped); AFTER exit 2 NOT MEASURED
  naming `test_edition_api.py (19 tests)`, reason, TEST_DATABASE_URL. Evidence:
  `harness-local/agent-workflow/evidence/lanes/verify-changed-skip-blind-1/vcsb-before-after.txt`.
- Mutation (refusals disabled): 3 tests red incl. db-skip green 0; restored; green.
- Real `make verify-changed BASE=08386e4eb`: no env exit 0 green 350 passed / 0 failed / 1
  skipped in 372.3 s; with `TEST_DATABASE_URL` (disposable `vcsb1_real`, dropped after) exit 0
  green 350 passed / 0 failed / 1 skipped in 414.0 s. The 1 skip is `test_view.py`'s dirty-wall
  baseline (partial, non-env); neither selection has a DB test.
- Owning tests (`test_verify_changed.py`, `test_verify_changed_selection.py`,
  `test_skip_guard.py`, `test_land_check.py`): 66 passed in 44.32 s (no env).
- `check_sizes --changed 08386e4eb`: 6 changed files, 0 over budget, 0 over ceiling;
  `static_delta --base 08386e4eb`: PASS (0 introduced); seam exit 0; verify-static-changed green;
  `rederive` clean at the final commit (0 of 4 walls to re-read); `tip-audit --require-tip`
  at the final commit: 1 red = lander's stale `evidence/suite_green.json` receipt (sabotage
  64/64 BITE green at 0b288c415, scenarios/parameter-proofs/parity ok, 0 stale); log-lint: own worklog 0
  defects (whole-tree exit 1 is the pre-existing `verify-changed-plugin-edges-1.md` §10 red).

## Next command
- Reviewer: verify `scripts/skip_guard.py` + the red-first tests; lander merges
  `lane/verify-changed-skip-blind-1`, then runs `make land-suite` at the merged tip to refresh
  the suite receipt (the only tip-audit red).

## Last thing that worked
- Owning tests 66 passed; before/after proof exit 0 → 2 with the deduped sentence; rederive 0
  stale walls at 0f2b06572.
