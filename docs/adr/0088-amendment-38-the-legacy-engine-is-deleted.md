# ADR-0088 amendment 38 — the legacy engine is deleted

**TL;DR:** the legacy composer engine, its columns and its stored editions are deleted (ADR-0088 am.38).

| | |
|---|---|
| **Status** | Proposed (drafted with the deletion; the owner's 16 Dec decisions are recorded here, a human accepts it) |
| **Date** | 16 December 2026 |
| **Amends** | ADR-0088 (the curated engine), amendment 09 (curated-only cutover), ADR-0089 |
| **Authorized** | Owner decisions of 16 December 2026 (recorded below and in `docs/decisions.md`) |

## Context

Amendment 09 made curated the only engine and promised to remove the old one once its
active consumers had a curated-native replacement. S2 removed those consumers: the
preview else-branch, sketch, `/layout` and the frontend layout model, the tag dry-run,
the legacy pipeline services and `app.rankers`' last importers. What remained was the
engine itself (`backend/app/composition/`, 35 Python modules and 4 metric JSONs,
7,609 LOC at the merged S2 tree), its tests and fixtures, its five stale design pages,
and the schema and stored rows that only it wrote.

The owner ruled on 16 December 2026 (his words, recorded in the brief and here):

1. **Migration 0043** drops `profiles.composer` (+ its CHECK) and `profiles.layout`,
   and the legacy-only edition columns — **conditioned on verifying that no current
   curated reader or test uses them**.
2. **Delete stored history too:** *"yes also delete anything legacy, I want our latest
   current curation; 3"* — every stored edition not produced by the current curated
   composer (legacy **and** older curated rows) with its dependent rows; `item_versions`
   stay.
3. **`app.rankers` is deleted** with the legacy engine.
4. **Reader/API:** a stored edition the reader cannot render is a **plain 404** — no
   `unsupported_edition` contract; remove the frontend's legacy read attempts and any
   backend legacy branch; tests assert 404.

## The decision

### 1. Migration 0043 — the columns

Dropped (verified legacy-only by grep at the merged tree):

- `profiles.composer` and its CHECK `profiles_composer_known`;
- `profiles.layout` and the generated `layout_schema` derived from it;
- `editions.composer_reasons` (no writer since S2 removed the legacy fallback);
- `editions.layout_schema` (the generated schema number of the legacy `frozen_layout`).

**Correction to the owner's list, proved by grep before the change:** three of the five
edition columns the brief named "legacy-only" are **curated-owned at this tree** and are
**kept**: `editions.frozen_layout` holds the curated style (`curated_record.py::frozen_style`),
`editions.composer_plan` holds the curated editorial plan and critic summary (written by
`composer_plan`, read by `repositories/curated_history.py`, `curated/probes/outcomes.py` and
`api/v1/editions.py`), and `editions.composer_version` is the curated binding claim
(`services/composer_record.py::check_binding` reads it at every write). Dropping them would
delete the curated edition's own record. The owner's condition ("once you verify no current
curated reader/test uses them; if any curated path reads one, stop and report") therefore
stops on those three and goes ahead on the other two profile columns and two edition columns.

### 2. Migration 0043 — the destructive delete

`DELETE` every edition whose `composer_version IS DISTINCT FROM 'curated/13'` — the value the
curated composer writes today (`composer_record.CURRENT_VERSION` =
`curated/` + `SCHEMA_VERSION`; the migration freezes the literal, and
`tests/test_migration_legacy_engine_drop.py` pins it to the living constant). Its
`edition_items` and `edition_cuts` rows (RESTRICT) are deleted first; `edition_page_plans`,
`item_reads`, `publication_requests` and `qualifications` follow by `ON DELETE CASCADE`; the
ratings `profile_item_seen.first_edition_id` and `item_highlights.origin_edition_id` go
`NULL` by their own `ON DELETE SET NULL`. **`item_versions`
are untouched** — they are source content, not composition.

This is **[[Destructive]] and [[Irreversible]]**. The rows deleted here are not restorable
from the migration: the downgrade restores the dropped columns empty (the profiles `layout`
comes back with a placeholder `{"schema": 1}` so the generated NOT NULL `layout_schema`
computes, then its default is dropped) and never resurrects an edition, a plan or a row.
Recovery would need a backup taken before the migration.

Rehearsal on a scratch Postgres migrated to 0042, seeded with one legacy edition, one
`curated/1` edition and one `curated/13` edition (16 Dec rehearsal SQL + output in
`evidence/worklogs/lanes/legacy-composer-s3.md`): after `upgrade head` the two old editions,
their plans, items and cut row are gone; the current edition's `frozen_layout` and
`composer_plan` hashes are byte-identical; `item_versions` count is unchanged; the columns
are gone and `frozen_layout` / `composer_plan` / `composer_version` stay.

### 3. The code and its surface

- `backend/app/composition/` (35 `.py`, 4 `metrics/*.json`) and its remaining legacy tests
  and fixtures are deleted; `app.rankers` had no code left after S2, and its import-linter
  entries are deleted.
- `scripts/check_page_contract.py`, `scripts/check_dead_names.py`, their pins and tests,
  `test_page_contract.py`, `test_composition_dead_names.py`, `harness/corpus/page-contract-edition-no1.json`,
  the frontend `page-contract-edition-no1.json` fixture and the legacy In Brief rail tests
  are deleted; `size_budgets.json` is pruned to the surviving files.
- The five stale design pages are deleted: `composition.md`, `composer-design.md`,
  `looks-and-arrangement-design.md`, `layout-and-rendering.md`, `page-contract.md`.
  `composition-engine*.md` and `curated-edition-*` stay and describe one engine; the ADRs
  stay (the deleted paths they recorded are licensed in `scripts/doc_path_ledger.json`).
  `docs/schema.md` is regenerated from a database at 0043; `docs/data-model.md` records the
  one-engine model and the deletion.
- `harness/harness.toml` drops the `composition` domain path, its seam check and its
  doc-trigger rule; `scripts/stack_rules.json` drops the deleted scripts/docs rows.

### 4. The reader's answer

A stored edition the current reader cannot render answers the **same plain 404** as an
unknown id (`{"code": "not_found"}`) on the detail, plan and cuts routes; there is no
`unsupported_edition` error shape. The backend's legacy item-select branch, its legacy
detail fields and the frontend's `composer_version.startsWith('curated/')` gates are
removed. The API's 404 is the one place that decides; the reader simply never receives
another edition.

## What is kept

- Current curated editions (`composer_version = 'curated/13'`), with their
  `edition_page_plans`, `edition_items`, `edition_cuts` (empty for curated),
  `frozen_layout`, `composer_plan`, `frozen_sources`, page counts.
- `item_versions` (source content, append-only) and every other table.
- All ADRs and historical worklogs; the accepted decisions still record what was measured.

## Rollback

None for the deleted rows — they are gone by design (ADR-0088 am.09 §6 permitted this only
under a separate explicit authorization, which the owner gave on 16 December 2026). The
schema downgrade restores only empty columns and never brings an edition back. Rolling back
the code would require an older revision and a pre-migration database backup, and the older
engine could then read nothing that 0043 deleted.

## Alternatives considered

- **Keep the old rows inert (am.09's first choice):** rejected by the owner on 16 Dec —
  the workspace wants the current curation, not a museum.
- **Delete only legacy rows, keep older curated ones:** rejected — the reader has no
  contract to draw anything older than the current schema, so they would be 404 rows.
- **Build an `unsupported_edition` error:** rejected by owner decision 4 — one plain 404,
  no second shape to keep.
- **Drop all five edition columns the brief named:** rejected on evidence — three are the
  curated edition's own record.

## References

- ADR-0088 amendment 09 — `docs/adr/0088-amendment-09-curated-only-cutover.md`
- ADR-0089 — `docs/adr/0089-a-curated-edition-stores-its-page-plans.md`
- Study — `harness-local/agent-workflow/records/studies/legacy-composer-cutover-2026-12-16.md`
- Rehearsal + counts — `evidence/worklogs/lanes/legacy-composer-s3.md`
