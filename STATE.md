# STATE — lane edition-api-leak-1

**Status: complete on branch `lane/edition-api-leak-1` (no merge, no push).**
Floor: origin/land/final5 @ 9c079cb3b. Worktree: /tmp/wt-eal1 (uv run; no .venv, uv provisions).
Brief: harness-local/agent-workflow/briefs/edition-api-leak-1.md.
Review: (pending `edition-api-leak-1`).

## Fix
- `backend/tests/test_edition_api.py` imports `_no_committed_row_leaks` from `tests.fixtures_db`
  (one line, `# noqa: F401 - autouse fixture`), matching the four existing opt-ins.
- Size: file was 503/503 lines, so the opt-in's line was paid by deleting `_auth_cookie`'s unused
  return (`return raw` + annotation; 19 of 19 callers discard it). File stays 503/503.
- No assertion weakened; `fixtures_db.py` and `test_test_architecture.py` unchanged.

## Red-first (fresh disposable DBs, head 000000000043)
- `rev_eal1_before` (no opt-in): 19 passed; left 25 users / 21 profiles / 9 jobs / 13 editions /
  19 sessions / 17 sources / 18 items / 18 item_versions / 14 edition_items / 14 edition_cuts /
  14 profile_item_seen / 17 profile_sources / 14 qualifications / 70 qualification_matches.
- `rev_eal1_after` (opt-in): 19 passed; every public table 0 rows (only `alembic_version`=1).
- `rev_eal1_mut` (opt-in line removed): 19 passed; same leftovers returned (25/21/9/13/19).
- Existing polluted DB `rev_eal1_before`: 19 passed, counts unchanged (25/21/9/13/19) — fixture
  sweeps only the ids it minted.

## Checks (at 70d9988c8 unless noted)
- owning tests: test_edition_api.py 19 passed (fresh + existing DB), test_test_architecture.py 12 passed.
- `make verify-changed BASE=9c079cb3b` (with `TEST_DATABASE_URL` exported): green rc 0, 38.3 s
  (static 13.4 s + tests 22.7 s; 19 passed, 0 skipped).
- `make check-sizes-changed BASE=9c079cb3b`: 0 over budget, 0 over ceiling (503/503).
- `make verify-static-delta BASE=9c079cb3b`: PASS (0 introduced).
- seam: `uv run harness/bin/harness.py check --fail-on-seam --base 9c079cb3b` exit 0.
- tip-audit first pass: 82/84 — suite receipt stale (lander's), scenarios wall STALE (our changed
  test file is 1 of 128 inputs); refreshing next.
- log-lint own: to verify after commit.

## Next command
- `make walls-refresh` (re-read scenarios wall, 6.1 s), commit stamp, `uv run python scripts/rederive.py`
  at final commit, re-run tip-audit, confirm own log-lint green.

## Open question
- none.
