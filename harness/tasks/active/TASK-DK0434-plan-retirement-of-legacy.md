---
id: TASK-DK0434
title: "Plan retirement of legacy composition and curated v1"
owner: "Dhruv Khatod"
branch: "feat/composition-overhaul"
base: "e9bf68e990be6b0124e539322d0868b6530e3add"
status: IN_PROGRESS
subproject: "composition"
depends_on: []
created: "2026-11-19"
updated: "2026-11-19"
---

## Goal

Give the owner an evidence-based, reversible retirement and cutover plan.

## Non-goals

Do not alter code, data, ADR decisions, or credentials. Do not commit.

## Definition
- **Assumptions and readings:** Read-only permits this task and recall record only. Inspect schema and source, not private database contents.
- **Questions asked:** The owner requested a plan before deletion. Defer policy choices to the owner.
- **Beyond the ask:** Preserve historical readability and identify safe rollback and destructive-operation gates.
- **Raw material:** Current source, migrations, active ADRs, schema, product direction, and active task records.
- **Method and tools:** Trace callers and persistence with repository searches. Inspect database locations without opening user data.
- **Independent proof:** Future consumer-level tests, migration rehearsal, backup restore and owner-reviewed counts must falsify the cutover plan.
- **Rewritten ask:** Map both legacy paths and persisted versions, then propose a staged, reversible cutover with explicit decisions and gates.

## Budget
- Proportionate read-only investigation.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** The owner can choose and sequence safe removal.
- **Plausible failure:** A historical reader, plugin, settings path or stored version is missed.
- **Falsifier:** Search the writer and consumer paths independently; require restoration and historical-reader proofs before removal.

## Plan
1. Inspect current direction and accepted ADR constraints.
2. Trace composition producers, consumers, data and migrations.
3. Report staged cutover, safe inventory, dependencies and choices.

## Progress
- 2026-11-19: Inspected current worktree, ADRs, schema, consumer paths and database filenames. Did not open databases or credentials.

## Recall
### 2026-11-19T22:37:37+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX

## Artifacts
- Owner-facing investigation report.

## Claims
| claim | probe | result | not proved |
|---|---|---|---|
| The accepted v2 decision retains v1 readers. | `docs/adr/0088-amendment-07-source-chrome-version.md` | Existing v1 plans stay readable. | No runtime compatibility claim. |
| Legacy composition is still selected. | `backend/app/services/compose.py:278` | Profile and preview layout dispatch to different paths. | Does not count stored editions. |
| Existing data locations need owner review. | `compose.yaml` and filename-only scan | Named Postgres volume, optional remote target and two cloud backup filenames exist. | No database or backup contents inspected. |

## Blockers
- Owner decisions and any required ADR approval precede implementation.

## Terminal Status
- **Current state:** Investigation reported; owner decisions and any ADR approval remain open. No code or data changes.
- **Next action:** Owner chooses historical retention and approves any changed decision; implementation requires a separate task and gates.
- **PR:** None.
- **Merge commit:** None.

## Owner clarification and concrete retirement plan

On 2026-11-20, the owner chose to leave existing legacy and curated-v1 edition data inert while removing the corresponding readers and compatibility code. Existing database records and backups are not authorized for deletion. The owner chose a curated-native replacement for the old layout settings and preview, rather than maintaining legacy layout controls or removing settings without replacement. The owner initially chose the proposed two-preset option, then clarified that existing settings mockups show more choices and asked us to inspect them first; additional presets are a later nice-to-have. Do not treat a two-preset-only interface as the approved design. The owner chose an unsaved preview of current material and reading history, not a frozen snapshot; a later scheduled edition may differ. The owner endorsed settings v5 as the visual direction, especially the Look gallery, but said to ignore section and other customization for now. The first-cut design, detailed preview and failure contract and affected ADR decisions still need review.

The owner clarified that this development workspace does not require legacy support. Retirement means deleting the old engine and curated-v1 surface, not retaining compatibility indefinitely. This supersedes the earlier assumption that all historical editions must remain readable; it does not itself authorize deleting data or backups. The current worktree contains concurrent uncommitted work. All observations below describe this worktree, not a released baseline.

### Findings
- `backend/app/services/compose.py:278` chooses curated only when `profile.composer == curated` and no draft layout is passed. A settings draft preview still goes through the old engine, even for a curated profile. The worker calls this same service in `backend/app/worker.py:401-426`; the API preview calls `plan` in `backend/app/api/v1/editions.py`. Removing the engine without replacing the preview contract breaks a real consumer.
- Migration `0019_composer_engine` sets the database default to `legacy`; migration `0020_curated_page_plans` extends the constraint. `backend/app/repositories/editions.py` also defaults its Profile model to legacy. New profile creation omits composer in `backend/app/repositories/profiles.py`. Change the actual database default and existing profiles, or remove the selector and its dispatch in the same cutover; changing only a Python default is insufficient.
- Settings includes authored layouts, draft preview routes and controls under `frontend/src/lib/settings` and `frontend/src/routes/papers/[slug]/settings/preview`. Map and replace or explicitly remove each old-engine capability before deleting its caller; do not claim curated preview has feature parity without a consumer test. This is a reader-visible design decision.
- Legacy and curated persisted editions use different detail payloads in `backend/app/api/v1/editions.py:396`; curated plans are separately read from `edition_page_plans` and frontend reader branches on the composer version. Historical legacy editions cannot be assumed to render after removing old renderer and adaptation paths. Curated v1 stored plans are also distinct from new v2 plans. Current contracts accept v1, and `backend/tests/test_curated_v2_cutover.py` exercises both rejection of v1 composition inputs and version binding. Separate obsolete compatibility assertions/fixtures from v2 safeguards; do not delete mixed-version rejection or new-engine binding tests just because they mention v1. Audit reader fixtures and e2e tests for v1 assumptions before deletion.
- Preserve shared new-engine infrastructure: `edition_items` for reads/articles, `edition_page_plans`, user-scoped repositories, edition writer, version binding, refusal reasons, and reader/print/navigation flows. Old `app.composition`, rankers, settings and frontend renderers need caller-by-caller classification rather than wholesale directory deletion. Plugin ingestion and item schema versions are not curated-v1 versions.
- Accepted ADR-0088 amendment 07 explicitly requires stored v1 editions to remain readable; accepted ADR-0089 sets curated plan persistence, no fallback, user scoping and reader behavior. The new direction conflicts with the former. Obtain an accepted amendment or superseding ADR before removing that promise, and revise other affected current documentation. `harness/harness.toml` gates composition/rankers, curated, repositories/migrations, API and renderer paths; `backend/app/features/` and `backend/app/decision/` are spec-tier and require accepted ADR plus human review before touching. Migrations also trigger generated digest and API changes trigger generated client. Do not infer that an old ADR context accurately describes the present source.

### Smallest safe phases
1. Agree on the product contract: new-only composition, the settings/preview replacement or deliberate removal, and the fate of old editions. Record the changed historical-readability decision in an accepted ADR and cover seams before implementation. Establish an explicit cutover boundary and stop concurrent writes during any later data action.
2. On an isolated disposable database, implement a single new-engine dispatch for scheduled/manual jobs and preview. Either migrate profiles and default to curated before removing the selector, or remove the selector with a forward migration; prefer removing it if no real choice remains. Keep the existing append-only edition/item-version invariant. Test new and pre-existing profile behavior, scheduled/manual jobs, failure propagation, persisted v2 plan binding, owner scoping, article opening and print. Replace the settings surface according to the agreed contract, not by routing its legacy draft JSON into curated implicitly.
3. After the new path is proved, delete unreachable old engine, legacy preview/layout and renderer code, and curated-v1-only readers, validators, fixtures and tests. Keep independent v2 behavior and version-mismatch tests. Audit imports and actual consumers; update generated API/client and docs as triggered. Tests need a real persisted v2 edition through worker/API/reader/print, not only fixtures. Use the final revision and prescribed isolated full verification; concurrent work requires coordination.
4. Treat persistence cleanup separately from code deletion. A forward migration of profiles/schema is a database mutation; removing old editions/plans, resetting volumes, deleting snapshots, or dropping columns is destructive. First obtain explicit owner authorization, identify exact environment and affected rows using scoped approved inventory, prove a restorable backup in an isolated environment, and document stop/rollback boundaries. Delete legacy and curated-v1 records only if expressly authorized; do not UPDATE immutable editions or item_versions. If historical records remain while readers are removed, disclose that they are unreadable and do not claim rollback without compatible code plus retained data. Backups have a separate retention/deletion decision, and should not be erased as a side effect of code retirement.

### Decisions for owner
1. **Answered:** Legacy and curated-v1 editions may become unreadable. Leave their records and backups inert; do not delete data as part of cutover.
2. **Partly answered:** Replace legacy layout settings and preview with a curated-native flow and an unsaved current-material preview. Inspect the settings mockups before defining first-cut controls; additional presets are a later nice-to-have.
3. **Deferred:** If data cleanup is later desired, identify exact database environments, backup sets, and restore window. Approve destructive actions separately after inventory and a restoration rehearsal.

## Verification
- Read-only source, migration, documentation and task inspection only. No database access, browser, product edits, deletion, or production verification. One exploratory shell command failed due to quoting; it was rerun successfully. No READY_FOR_REVIEW gate was run because unrelated active work shares the worktree and this task has no code changes.
