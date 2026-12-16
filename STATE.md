# STATE — lane legacy-composer-s2-backend

**Branch:** `lane/legacy-composer-s2-backend` off `origin/land/final5` = `8c4d8e04f`.
**Worktree:** `/tmp/wt-lc2`.

**Next command:** rederive/walls-refresh at final commit, then `make verify-changed BASE=8c4d8e04f`
and finish report. Note: lint-imports has a pre-existing broken contract on base
(`app.curated.flow` -> `app.curated.styles`, page_air.py:72); verify-changed falls back to the
whole suite because deleted files have no importers to attribute.

## What exists

- **Chunk 1:** rehome 7 shared helpers to `app/core/`; importers point at new paths.
- **Chunk 2:** legacy consumers deleted: preview legacy branch (curated-only), layout route/
  schemas/services + preset/update_layout, tag dry-run, pipeline services, app.rankers,
  composer_record intent residue; ComposeService.plan curated-only with CuratedQuestionRefused;
  docs/openapi/TS client updated.
- **Chunk 3:** profile creation inert `{"schema": 3}` layout placeholder; legacy compose/preview
  tests removed or repointed; slow suites verified against disposable Postgres.
- **Chunk 4:** dead size budgets pruned; pyrefly/dead-file pins and doc citations paid down;
  frontend generated-client fallout fixed minimally (local ResolvedBlock/ChosenBlock types in
  layout.ts; deleted rank.parity.test.ts); walls re-signed green.
