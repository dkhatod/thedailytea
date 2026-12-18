# STATE — lane edition-api-leak-1

**Status: in progress on branch `lane/edition-api-leak-1` (no merge, no push).**
Floor: origin/land/final5 @ 9c079cb3b. Worktree: /tmp/wt-eal1 (uv run; no .venv, uv provisions).
Brief: harness-local/agent-workflow/briefs/edition-api-leak-1.md.

## Done
- `backend/tests/test_edition_api.py` now imports `_no_committed_row_leaks` from
  `tests.fixtures_db` (one line, `# noqa: F401 - autouse fixture`), matching
  test_compose_service.py / test_evaluation_db.py / test_job_queue.py / test_load_pool_baseline_db.py.
- Red-first on fresh disposable DBs (head 000000000043), 19 passed in each case:
  - `rev_eal1_before` (no opt-in): left 25 users / 21 profiles / 9 jobs / 13 editions /
    19 sessions / 17 sources / 18 items / 14 edition_items / 14 edition_cuts / 18 item_versions.
  - `rev_eal1_after` (opt-in): every public table 0 rows (only `alembic_version`=1).
  - `rev_eal1_mut` (opt-in removed): 25 users / 21 profiles / 9 jobs / 13 editions / 19 sessions returned.
  - Existing polluted DB `rev_eal1_before`: counts unchanged before/after (25/21/9/13/19) — fixture
    sweeps only the ids it minted.

## Next command
- `make verify-changed BASE=9c079cb3b`, `make check-sizes-changed BASE=9c079cb3b`,
  `make verify-static-delta BASE=9c079cb3b`, seam (`harness/bin/harness.py check --fail-on-seam`),
  `rederive.py` at final commit, `tip-audit --require-tip`, own log-lint green, worklog + §10.

## Open question
- none yet.
