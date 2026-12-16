# STATE — lane dead-code-prune-1

**Base:** `origin/land/final5` = `8c4d8e04f`. **Branch:** `lane/dead-code-prune-1` · **Worktree:** `/tmp/wt-dcp1`.

**Next command:** run the lane checks at the final commit (`verify-changed BASE=8c4d8e04f`, frontend
vitest + svelte-check, `check_sizes.py --changed`, `static_delta`, `lint-imports`,
`scripts/rederive.py`, `make tip-audit ARGS=--require-tip`) and write the report.

## What exists

Zero-reference deletions re-probed at the base with the scout rule (AST/word grep across
app/tests/scripts/plugins/frontend/harness/docs, dynamic sites, git log): 13 backend symbols
(+ cascades: `Database.sync_engine`, `_IDS`, `_COUNT_LINKS`, `REASON_KIND`, `MORE_BLOCK`,
`repositories.plugins.get_config_schema`, `SessionRepository.revoke` + its 2 tests), the 34
`request.state.audit_user` writes, and 14 frontend zero-ref exports (whole `disclosure.ts` deleted).
`backend/vulture_baseline.txt` regenerated: 23 rows removed, 0 added; vulture @100 exit 0.

## Open question

None blocking; `also_items` in `story_also.py` is test-only (kept, listed in report).

**Last thing that worked:** ruff check + format clean; vulture @60 regenerated baseline = 459 rows.
