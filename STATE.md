# STATE — lane legacy-composer-s2-backend

**Branch:** `lane/legacy-composer-s2-backend` off `origin/land/final5` = `8c4d8e04f`.
**Worktree:** `/tmp/wt-lc2`.

**Next command:** run `make concepts ARGS=--write`, `scripts/rederive.py` at final commit; then
`make verify-changed BASE=8c4d8e04f`, `check_sizes --changed`, `static_delta`, `lint-imports`,
`make tip-audit ARGS=--require-tip`.

## What exists

- **Chunk 1:** rehome 7 shared helpers to `app/core/` (paywall, facets, itemtime,
  ingest_versions, item_kinds, item_ref, edition_limits); importers point at new paths.
- **Chunk 2:** deleted legacy consumers: preview legacy branch (curated-only), layout route/
  schemas/services + preset/update_layout, tag dry-run, pipeline services, app.rankers,
  composer_record intent residue; ComposeService.plan curated-only with CuratedQuestionRefused;
  docs/openapi/TS client updated.
- **Chunk 3:** profile creation writes inert `{"schema": 3}` layout placeholder (generated
  layout_schema NOT NULL) and relies on curated composer default; legacy compose/preview tests
  removed or repointed; verified slow suites against disposable Postgres `dailytea_lc2_test`.
