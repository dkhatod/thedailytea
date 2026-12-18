# STATE — lane edition-api-leak-1

**Status: complete on branch `lane/edition-api-leak-1` (no merge, no push).**
Floor: origin/land/final5 @ 9c079cb3b. Worktree: /tmp/wt-eal1 (uv run; no .venv, uv provisions).
Brief: harness-local/agent-workflow/briefs/edition-api-leak-1.md.
Review: pending `edition-api-leak-1`.

## Fix
- `backend/tests/test_edition_api.py` imports `_no_committed_row_leaks` from `tests.fixtures_db`
  (one line, `# noqa: F401 - autouse fixture`), matching the four existing opt-ins.
- Size: the file was 503/503 lines, so the opt-in's line was paid by deleting `_auth_cookie`'s
  unused return (`return raw` + annotation; all 19 callers discard it). File stays 503/503.
- No assertion weakened; `fixtures_db.py` and `test_test_architecture.py` unchanged.

## Red-first (fresh disposable DBs, head 000000000043)
- `rev_eal1_before` (no opt-in): 19 passed; left 25 users / 21 profiles / 9 jobs / 13 editions /
  19 sessions / 17 sources / 18 items / 18 item_versions / 14 edition_items / 14 edition_cuts /
  14 profile_item_seen / 17 profile_sources / 14 qualifications / 70 qualification_matches.
- `rev_eal1_after` (opt-in): 19 passed; every public table 0 rows (only `alembic_version`=1).
- `rev_eal1_mut` (opt-in line removed): 19 passed; same leftovers returned (25/21/9/13/19).
- Existing polluted DB `rev_eal1_before`: 19 passed, counts unchanged (25/21/9/13/19) — fixture
  sweeps only the ids it minted.

## Checks
- owning tests: test_edition_api.py 19 passed (fresh + existing DB), test_test_architecture.py 12 passed.
- `make verify-changed BASE=9c079cb3b` (with `TEST_DATABASE_URL` exported): green rc 0, 38.3 s
  (static 13.4 s + tests 22.7 s; 19 passed, 0 skipped). Without `TEST_DATABASE_URL` the DB tests
  skip and the gate exits 2 (indeterminate) — env requirement, not a code red.
- `make check-sizes-changed BASE=9c079cb3b`: 0 over budget, 0 over ceiling (503/503).
- `make verify-static-delta BASE=9c079cb3b`: PASS (0 introduced, 0 pre-existing).
- seam: `uv run harness/bin/harness.py check --fail-on-seam --base 9c079cb3b` exit 0.
- `rederive.py` at f97db94ae: every pin matches, 0 of 4 walls to re-read, census tip-audit
  consumers 152/102, projection quotes 111+90+152+46=399, report page --check green.
- wall refreshes: scenarios 5.8 s (49 cases, green at 4527e76f7); sabotage 177.1 s (60/60 guards
  bit, green at 4f9d091a9) after census.json moved.
- `make tip-audit ARGS=--require-tip` at f97db94ae: 82/83, 1 red = suite green receipt is the
  lander's (lane cannot run land-suite), 0 of 4 walls stale.
- log-lint own: green (31 pre-existing red tracked logs at floor, our lane not among them).

## Next command
- Review `edition-api-leak-1`; lander runs land-suite at the merged tip for the suite receipt.

## Open question
- none.
