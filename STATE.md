# STATE — lane legacy-composer-s3

**Branch:** `lane/legacy-composer-s3` (worktree `/tmp/wt-s3`), off `origin/land/final5` (`8abaa7ce6`)
with both S2 stack branches merged `--no-ff`. Worklog: `evidence/worklogs/lanes/legacy-composer-s3.md`.

## Status: cutover complete, ready to land

- ADR-0088 amendment 38 proposes the deletion and records owner decisions 1-4. Grep correction: the
  curated-owned edition columns (`frozen_layout`, `composer_plan`, `composer_version`) are kept;
  `profiles.composer` (+ CHECK), `profiles.layout` (+ generated `layout_schema`),
  `editions.composer_reasons`, `editions.layout_schema` are dropped by migration 0043.
- 0043 (`backend/migrations/versions/20261216_1800_0043_legacy_engine_drop.py`) deletes every edition
  whose `composer_version` is not `curated/13` plus its items/cuts (plans/read/publish/qualifications
  cascade; item_versions stay), rehearsed on a scratch DB (worklog §3).
- The legacy engine (35 py + 4 JSON, 7,609 LOC), 41 legacy test/fixture files (8,434 LOC), 5 stale
  docs, 4 scripts and 2 page-contract fixtures are deleted; docs aligned; budgets pruned.
- Reader: detail/plan/cuts answer a plain 404 for any edition not current curated; frontend legacy
  read gates removed.

## Next command (lander)

Review and accept ADR-0088 amendment 38, then land; the only red is the stale
`evidence/suite_green.json` receipt (`make tip-audit` 69/70 at `a2742a305`), owned by the lander.

## Last thing that worked

`TEST_DATABASE_URL=postgresql://dailytea:dailytea@localhost:5432/tdt_s3_test uv run pytest
backend/tests/test_migration_legacy_engine_drop.py backend/tests/test_edition_readable_404_db.py
backend/tests/test_edition_plan_api.py -q` -> 15 passed; `static_delta --base 8abaa7ce6` PASS;
sabotage 47/47 BITE, proofs 17/17, scenarios 49, parity 76; `check_doc_citations` green.

## Pass 2 (lane/legacy-composer-s3-pass2, off `1027d161e`)

Closed the reviewer's 2 blockers + 2 cheap followups (see
`evidence/worklogs/lanes/legacy-composer-s3-pass2.md`):

- `backend/tests/test_papers_api.py`: wrapped the docstring (ruff E501) + `ruff format`
  (static_delta red introduced after the lane's earlier PASS).
- `scripts/view.py`: `census` `full_budget_bytes` 18327 -> 18315 (matches
  `evidence/projection/census.json` `explain map`; the literal stays a literal so the
  test's equality check is not tautological).
- `backend/tests/test_migration_legacy_engine_drop.py`: `pytest.mark.slow` moved from the
  module to the DB test only, so the version pin runs under `-m "not slow"`.
- 0043 docstring + ADR-0088 am.38: dropped the `atlas_snapshots.edition_id` clause (table
  exists only on the unlanded atlas branch 0045).

## Next command (lander)

Re-derived at the final commit (rederive green, report/stamps committed, walls-refresh 0 of 4).
Run the land suite on the merged tree and land; the stale `evidence/suite_green.json` receipt is the
lander's. Commits: 2d6f324bb (fixes), 065b45ce9 (report), febfd1a16 (scenarios wall), + this log/state.
