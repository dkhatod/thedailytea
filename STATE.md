# STATE — lane legacy-composer-s3

**Branch:** `lane/legacy-composer-s3` (worktree `/tmp/wt-s3`), off `origin/land/final5` (`8abaa7ce6`)
with both S2 stack branches merged `--no-ff` (head `557b2b1c2` re-derived pins).
**Worklog:** `evidence/worklogs/lanes/legacy-composer-s3.md`.

## Owner decision 1 corrected by grep (report this)

`frozen_layout`, `composer_plan` and `composer_version` are **curated-owned at this tree** and are
KEPT: `services/curated_record.py` writes them (`frozen_style`, `composer_plan`), `composer_record.py`
binds `composer_version`, `api/v1/editions.py`, `repositories/curated_history.py` and
`curated/dev/outcomes.py` read them. Only `editions.composer_reasons`, `editions.layout_schema`,
`profiles.composer` (+ CHECK) and `profiles.layout` (+ generated `layout_schema`) are legacy-only.

## Next command

Implement 0043 + the 404 contract (red tests already committed and failing), then delete the
legacy modules/tests/docs and re-derive pins.

## Last thing that worked

Red tests: `TEST_DATABASE_URL=postgresql://dailytea:dailytea@localhost:5432/tdt_s3_base uv run pytest
backend/tests/test_migration_legacy_engine_drop.py backend/tests/test_edition_plan_api.py::test_an_edition_an_older_composer_wrote_is_a_plain_404 -q`
-> 4 failed (expected).
