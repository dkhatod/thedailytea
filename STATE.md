# STATE — lane dead-code-prune-1

**Base:** `origin/land/final5` = `8c4d8e04f`. **Branch:** `lane/dead-code-prune-1` · **Worktree:** `/tmp/wt-dcp1`.

**Next command:** push the branch for landing review (no merge/push from this lane); final checks
noted below are at the tip commit.

## What exists

Zero-reference deletions re-probed at the base with the scout rule (AST/word grep across
app/tests/scripts/plugins/frontend/harness/docs, dynamic sites, git log): 12 backend candidate
symbols (13 including `ledger_key`) + cascades (`Database.sync_engine`, `_IDS`, `_COUNT_LINKS`,
`REASON_KIND`, `MORE_BLOCK`, `repositories.plugins.get_config_schema`, `SessionRepository.revoke`
with its 2 tests), the 34 `request.state.audit_user` writes, and 14 frontend zero-ref exports
(whole `disclosure.ts` deleted). `backend/vulture_baseline.txt` regenerated: 23 rows removed,
0 added; vulture @60 and @100 clean. `scripts/tip_stamps.json` re-reads the `scenarios` wall at
`33a1de5ba` (input `backend/tests/test_repositories.py` moved).

## Checks run

- ruff check + format: clean (whole backend/scripts); `static_delta --base 8c4d8e04f`: PASS (0 new).
- `check_sizes.py --changed 8c4d8e04f`: 22 files checked, 0 over budget/ceiling.
- frontend: `npm run check` 0 errors (3 pre-existing warnings); vitest 14 files / 119 tests passed.
- `lint-imports`: same 1 pre-existing broken contract (`app.curated.flow.page_air -> app.curated.styles`),
  reproduced at base `8c4d8e04f`.
- `scripts/rederive.py`: every pin matches; `make tip-audit ARGS=--require-tip`: 65/65, 0 red, 0 stale.
- `make verify-changed BASE=8c4d8e04f`: backend selection = 217 test files run serially by
  `make tests` under the 600 s guard — it hit the guard (exit 2, 602.8 s), so the serial
  selected run is NOT a green; the same 217 files run `-m 'not slow' -n auto` = **1438 passed,
  47 skipped** (230.4 s). Frontend fallback (`disclosure.ts` deletion) whole suite green:
  171 files / 1708 vitest tests + 11 e2e smoke passed. Owning additions: `test_pictures.py` 18
  passed, `test_curated_stories_phase2.py -m 'not slow'` 11 passed (its slow live-day test fails
  identically at base `8c4d8e04f`), `test_repositories.py` 1 passed / 3 skipped (no DB),
  `test_openapi_artefact_is_fresh.py` 2 passed.

## Open question

None blocking; `also_items` in `story_also.py` is test-only (kept, listed in the worklog).
