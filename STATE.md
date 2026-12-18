# STATE — lane/backend-reds-at-land77-1

## Done
- Floor 8b4a44baa. Fresh-clone baselines in /tmp/fresh-br77 (no npm ci):
  fast 16 failed/5777 passed/226 skipped in 1113.66 s (18:33); slow 19 failed/792 passed/
  45 skipped + 1 teardown error in 464.34 s (7:44). One fast red (vitest e2e) only needs
  CI's `npm ci` step; after npm ci it passes (verified 1 passed in 3.28 s).
- Fixed all 16 fast + 19 slow reds: stale `profiles.composer`/`layout` SQL, stale
  `pin_legacy_composer`, `pay_owed_for_paper`->`pay_background`, `owed_rows` walker,
  weak ETag/304 restored on list/detail/cuts, `readable_edition` plan guard,
  `ComposeService.compose` request_key before plan/hook, `_whole_from` split to
  `picture_whole.py` with `ResponseTooLargeError` refusal, fake compose signatures accept
  `after_plan`, `test_picture_page_need` current version, stored-plan compat projection
  assertions, ghost allowlist codes, conftest owner fixture, product-fact rewording,
  nightly-verification doc alignment.
- Splits/new modules: compose_key.py, edition_readable.py, picture_whole.py (all <50 lines).
  rederive updated scripts/size_budgets.json, docs/concepts.md, scripts/concepts.json.

## Next command
- Commit; clone HEAD to /tmp/fresh-br77-after with fresh DB, npm ci, uv sync; run slow then
  fast suites detached; run verify-changed, sizes, static delta, seam, rederive at final,
  tip-audit, log-lint; write worklog + review.

## Last thing that worked
- Worktree targeted run of 8 fixed fast/slow files: 47 passed in 24.43 s; earlier 9-file
  targeted run 58 passed in 14.67 s; source_plugin 2 passed in 37.95 s.
