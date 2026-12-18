# ADR-0088 amendment 09: make curated the only composition engine


**TL;DR:** the cutover is curated-only: the legacy composer is deleted and only the curated engine composes.
- **Status:** accepted by the owner (1 Dec 2026; DECISIONS-LOG D79, bulk acceptance of every pending ADR). Was: draft; requires owner review and acceptance before implementation
- **Date:** 2026-11-20
- **Deciders:** the owner
- **Related:** ADR-0088 amendment 07, ADR-0089, TASK-DK0434, TASK-DK0442

## Context

The curated engine can compose and persist page plans, but the product still has
more than one composition path. A profile selects an engine. The database default
and profile creation still select the legacy engine. A draft-layout preview uses
that engine even when the profile selects curated. The current settings surface
edits the legacy layout model. Deleting the engine without replacing those paths
would leave product consumers broken.

ADR-0088 amendment 07 requires stored curated-v1 editions to remain readable.
ADR-0089 retains legacy editions until the cutover. The owner has since said that
this development workspace does not need legacy support. Retirement means deleting
obsolete engine and reader code, not maintaining it as a compatibility feature.
The owner chose a curated-native settings and preview flow. The owner also chose
to leave existing legacy and curated-v1 edition records inert and backups untouched.
That choice does not authorize deleting databases, edition records, or backups.

## Proposed decision

1. Make the curated engine the only engine for new scheduled, manual and preview
   composition. This supersedes ADR-0089's per-paper engine choice and legacy
   default, while retaining its transaction, scoped storage, structured failure
   and transport requirements. Remove the old engine, engine-selection paths, and
   old-only layout settings, previews and renderers after their active consumers
   have a curated-native replacement. Do not silently fall back to the old engine.
2. Replace the old layout-settings and draft-preview workflow with a curated-native
   one. A real unsaved preview composes current material and reading history; it is
   not a promise that a later scheduled paper will contain the same items. The owner
   noted that existing settings mockups show a richer design and more choices;
   additional presets are a later nice-to-have. The settings hierarchy, first-cut
   controls, transport and failure behavior require a separate owner-reviewed design
   informed by those mockups. Do not present an option as working until its effect is
   implemented and verified.
3. Retire the requirement to read legacy and curated-v1 editions. This supersedes
   the historical-v1 readability promise in ADR-0088 amendment 07 and any
   implication in ADR-0089 that the cutover authorizes deleting historical data.
   Leave their existing records, associated payloads and backups untouched; they
   may no longer be readable after the cutover. The product must
   not misrepresent an unsupported old edition as a successfully rendered new one.
   Specify the user-visible unsupported-edition behavior before implementation.
4. Continue to enforce ADR-0088 amendment 07 except for its historical-readability
   promise. Every new composition requires current-version facts, editorial plan,
   style and page plans; reject all-v1 as well as mixed or individually incompatible
   inputs. Bind stored versions before insertion. Removing v1 compatibility does not
   permit mutable editions, unscoped reads, hidden failures, or silent substitution.
5. Retain shared infrastructure needed by the curated product: edition items and
   reading state, persisted per-frame page plans, scoped repository access,
   structured reasons, article opening, reader navigation and A4 print.
6. Treat schema/profile migration and destructive cleanup as distinct actions.
   A forward migration may be designed to make existing profiles use the curated
   engine. Deleting edition records, databases, volumes or backups requires a
   separate explicit authorization that names the environment and data. This also
   covers deleting related rows or dropping columns or tables that contain historical
   payloads, even if a parent edition row remains. Do not update immutable editions
   or item versions to simulate a migration.

## Cutover evidence

Before removing the active legacy paths, demonstrate on an isolated database:

- New and existing profiles, scheduled and manual composition, and curated-native
  preview use the curated engine. Inject a failure through the real job and consumer
  boundary: the job fails, its `{kind, code, params}` reason reaches the reader,
  and no fallback legacy edition is created.
- A real newly composed edition persists version-bound A4 and phone plans and can
  be reopened, navigated, opened as an article and printed. Prove owner scoping and
  another user's 404 through the actual consumer boundary.
- The replacement settings and preview satisfy the separately approved design.
  Identify intentionally removed legacy capabilities; do not claim parity without
  testing it.
- Old engine and v1 compatibility paths have no active callers. Test all-v1,
  individually incompatible and mixed inputs at the editor and flow boundaries;
  reject mismatched editorial and page-plan versions at the writer before any
  insert. Check generated API artifacts, import boundaries, documentation triggers
  and the required final-revision verification gates.
- Rehearse the migration in isolation with representative legacy and curated-v1
  editions. Compare parent payloads, child plans and item associations before and
  after; establish write-quiescence and rollback boundaries. No authorized
  migration may rewrite or delete the historical material.
- Obtain owner review of the unsupported-edition contract before implementation.
  Test both legacy and curated-v1 requests through the reader and API, including
  another user's 404, without changing the records. Retaining data alone does not
  prove rollback or historical readability: old code may be needed to read it.

Reserved specification seams still require an accepted ADR and human review before
implementation. This draft is not that acceptance. The existing data and backups
remain outside the scope of deletion, even after this amendment is accepted.

## Consequences

The product can converge on one composition model and remove obsolete code rather
than maintaining two engines. Existing old editions may become inaccessible in the
current product; retaining their records is not the same as preserving readability.
A curated-native settings and preview design and a forward migration are required
before the old active paths can be removed. Reversing the cutover may require old
code as well as retained data.

## Alternatives considered

- **Keep both engines and all historical readers:** rejected by the owner as
  unnecessary for this development workspace.
- **Delete records or reset the database with the code:** not chosen. The owner
  chose to leave records and backups untouched; destructive cleanup is separate.
- **Remove old settings with no replacement:** not chosen. The owner chose a
  curated-native settings and preview flow; its concrete behavior remains open.

## References

- `docs/adr/0088-amendment-07-source-chrome-version.md`
- `docs/adr/0089-a-curated-edition-stores-its-page-plans.md`
- `docs/extension-seams.md`
- `harness/tasks/active/TASK-DK0434-plan-retirement-of-legacy.md` (retired; in git history)


## S2 backend evidence (16 December 2026)

The S2 backend lane removed the active legacy consumers and rehomed the seven shared
helpers to `app/core/`. Each cutover-evidence item it advances names its proof:

- **Curated is the only composer; no silent fallback.** A profile deliberately stored
  with `composer = 'legacy'` serves the curated plan (that flag and its test were deleted by
amendment 38).
  A service-level draft layout, sketch or desk-less `fullest` raises a
  `{kind, code, params}` reason: `test_curated_only_cutover.py::test_plan_refuses_a_draft_layout_with_a_reason`.
- **Removed consumers have no callers.** The layout editor routes answer 404
  (`test_layout_api_db.py::test_the_layout_route_is_gone`), the tag dry-run route is gone (405, `test_dk0164_tag_dry_run_api.py::test_the_tag_dry_run_route_is_gone`), a preview with
  a draft layout answers `422 preview_layout_unsupported`
  (`test_edition_preview_curated.py::test_a_curated_preview_refuses_a_draft_layout`) and
  sketch answers `422 invalid_preview_mode`
  (`test_edition_preview_curated.py::test_a_preview_refuses_sketch_as_an_unknown_mode`).
- **Writer binding stays enforced.** Version/plan mismatch is refused before insert
  (`test_curated_v2_cutover.py::test_curated_binding_matches_all_stored_versions`,
  `test_curated_compose_db.py::test_a_curated_version_without_a_plan_is_refused_before_the_write`).
- **Old records stay inert.** No S2 path updates or deletes `editions`, `item_versions`,
  `composer_plan` or edition page plans; the draft-layout/sketch refusal and the
  curated-only dispatch above prove no old row is recomposed. The unsupported-edition
  reader contract (am.09 §6) remains an open owner decision; S2 does not implement it.
