# STATE — lane legacy-composer-s2-backend

**Branch:** `lane/legacy-composer-s2-backend` off `origin/land/final5` = `8c4d8e04f`.
**Worktree:** `/tmp/wt-lc2`.

**Next command:** verify with disposable TEST_DATABASE_URL (slow legacy tests), regenerate
docs/concepts.md at the final commit, run verify-changed / check_sizes / static_delta /
rederive / tip-audit.

## What exists

- **Chunk 1:** rehome 7 shared helpers to `app/core/` (paywall, facets, itemtime,
  ingest_versions, item_kinds, item_ref, edition_limits); importers point at new paths.
- **Chunk 2:** deleted legacy consumers: preview legacy branch (curated-only, draft layout
  422 preview_layout_unsupported, sketch 422 invalid_preview_mode), legacy layout route/
  schemas/services + preset/update_layout, tag dry-run endpoint/service, pipeline services
  (archive/selection/compose_sections/edition_rows), app.rankers, composer_record dead
  intent residue; ComposeService.plan curated-only with CuratedQuestionRefused reason for
  layout/sketch/fullest-without-desk; docs + openapi + generated TS client updated.
