# STATE — lane legacy-composer-s2-backend

**Branch:** `lane/legacy-composer-s2-backend` off `origin/land/final5` = `8c4d8e04f`.
**Worktree:** `/tmp/wt-lc2`.

**Next command:** none for S2. Handoff: S2b (frontend layout model/look menu removal) and S3
(33 legacy engine files, migration 0043 drops profiles.composer/layout).

## What landed

- **Chunk 1:** rehome 7 shared helpers to `app/core/` (paywall, facets, itemtime,
  ingest_versions, item_kinds literal, item_ref, edition_limits); all importers point at new paths.
- **Chunk 2:** legacy consumers deleted: preview legacy branch (curated-only), layout route/
  schemas/services + preset/update_layout, tag dry-run, pipeline services, app.rankers,
  composer_record intent residue; ComposeService.plan curated-only with CuratedQuestionRefused;
  docs/openapi/TS client updated.
- **Chunk 3:** profile creation inert `{"schema": 3}` layout placeholder; legacy compose/preview
  tests removed or repointed; slow suites verified against disposable Postgres.
- **Chunk 4:** dead size budgets pruned; pyrefly/dead-file pins and doc citations paid down;
  frontend generated-client fallout fixed minimally (local ResolvedBlock/ChosenBlock types in
  layout.ts; deleted rank.parity.test.ts); walls re-signed green; census/report/taxonomy/
  escalation re-derived.

Known pre-existing reds on base 8c4d8e04f (unchanged by this lane): lint-imports broken contract
app.curated.flow -> app.curated.styles (page_air load_style), and
scripts/tests/test_law_check.py (LAW-QUEUE §82 pin). verify-changed falls back to the whole suite
because deleted files have no importers to attribute; its static and frontend stages are green and
the suite stops on the pre-existing law_check red.
