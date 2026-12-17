# STATE — lane legacy-composer-s3

**Branch:** `lane/legacy-composer-s3` (worktree `/tmp/wt-s3`), off `origin/land/final5` (`8abaa7ce6`)
with both S2 stack branches merged `--no-ff`. Worklog: `evidence/worklogs/lanes/legacy-composer-s3.md`.

## What is done

- Merge + derived pins at `557b2b1c2`.
- ADR-0088 amendment 38 written; owner decisions 1-4 executed, with the grep correction: the three
  curated-owned edition columns (`frozen_layout`, `composer_plan`, `composer_version`) stay; only
  `profiles.composer` (+CHECK), `profiles.layout` (+generated `layout_schema`),
  `editions.composer_reasons`, `editions.layout_schema` are dropped.
- Migration 0043 (`backend/migrations/versions/20261216_1800_0043_legacy_engine_drop.py`) rehearsed on
  a scratch Postgres (see worklog); reader 404 on detail/plan/cuts; frontend legacy gates removed.
- Legacy engine, 36 legacy tests, 5 stale docs, page-contract/dead-name sweep deleted; docs updated;
  size budgets pruned; type-ignore ratchet 349 -> 327.

## Next command

Commit the ratchet/STATE changes, re-read the four walls (`make sabotage`,
`make parameter-proofs`, `make scenarios`, parity command) and `scripts/rederive.py`, then write
`evidence/worklogs/lanes/legacy-composer-s3.md`, run `make verify-static-changed BASE=8abaa7ce6`,
`check_sizes --changed`, `static_delta`, seam gate and `make tip-audit ARGS=--require-tip`.

## Last thing that worked

`TEST_DATABASE_URL=postgresql://dailytea:dailytea@localhost:5432/tdt_s3_test uv run pytest
backend/tests/test_migration_legacy_engine_drop.py backend/tests/test_edition_readable_404_db.py
backend/tests/test_edition_plan_api.py -q` -> 15 passed. `scripts/check_doc_citations.py` green.
