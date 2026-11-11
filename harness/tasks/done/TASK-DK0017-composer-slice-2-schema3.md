---
id: TASK-DK0017
title: "Composer slice 2: schema 3 stores the placement"
owner: "Dhruv Khatod"
branch: "feat/composer-measurement"
base: "0d93ad6"        # stacked on TASK-DK0016, itself stacked on TASK-DK0015
status: DONE
subproject: "composition"
depends_on: ["TASK-DK0015", "TASK-DK0016"]
created: "2026-10-18"
updated: "2026-10-31"
---

## Goal

The database can hold the page. `editions` records the geometry, the type spec
and the page count it was composed with; `edition_items` records the grid cell,
the block, the role, the split position, the jump pointers and the measured
line count. The rules that make a half-placement impossible are `CHECK`
constraints, not code promises.

## Non-goals

- The layout solve and the writer that fills these columns. Slice 3.
- Pagination and jumps. Slice 4.
- Filler, holdovers, the quality gate. Later slices.
- Rendering. The frontend keeps its current path until slice 3 gives it stored
  placement to draw.

## Definition
- **Beyond the ask:** make the derived value *derived*. `layout_schema` is a
  generated column over `frozen_layout ->> 'schema'`, the same pattern
  `profiles.layout_schema` already uses, so the number cannot drift from the
  JSON it describes and the migration carries no backfill. A careful reviewer
  would also prove the migration is reversible and re-runnable before trusting
  it on someone's instance: it is, and both were run.
- **Raw material:** `docs/composer-design.md` §13–§14; the actual DDL in
  `docs/schema.md` (generated from a live database, never hand-edited); the
  existing `_guards.py` idempotency helpers; `profiles.layout_schema` as the
  precedent for a derived column.
- **Method and tools:** alembic migration with existence guards; regenerate
  `docs/schema.md` from a database at head with `scripts/gen_schema_doc.py`;
  behaviour proved by slow tests that run the real `CHECK`s against Postgres in
  a savepoint.
- **Independent proof:** a fresh database built only from migrations accepts a
  complete placement, rejects a half placement, rejects six malformed page
  references, rejects `4 of 3`, rejects a role outside the closed set, still
  accepts a schema-2 row with no placement, and derives `layout_schema` from the
  frozen JSON. Downgrade and re-upgrade leave the generated doc unchanged.
- **Rewritten ask:** give the edition a durable place to store where every item
  sits, and enforce the shape of that place so no writer can produce a page that
  cannot be drawn.

## Budget
- max_attempts: 3
- max_duration: 3h
- max_tool_calls: 60

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Migration `0006`: edition and item columns, plus `CHECK` constraints.
2. Models in `backend/app/models/__init__.py`.
3. Regenerate `docs/schema.md` from a database at head.
4. Fix `docs/composer-design.md` §14 (`col` was missing from the table) and
   `docs/data-model.md` §5/§8, which still described `placement_type` and
   `window_start` — columns that never existed.
5. Slow tests in `backend/tests/test_schema_invariants.py`.
6. `make verify-fast`, `make verify-full`.

## Progress
- 2026-10-18: migration written with guards, applied to a fresh database,
  downgraded, re-applied. `pg_dump`-level check via the doc generator: identical
  output before and after the cycle.
- 2026-10-18: found the design's own gap — the placement table listed `row` and
  spans but no `col`, so two blocks could not share a row. Added `col` to the
  migration and the doc.
- 2026-10-18: found pre-existing doc drift. `docs/data-model.md` described
  `edition_items.placement_type`, `points_to_edition_item_id`, `module index`,
  `slot index`, and `editions.window_start/window_end/ceiling`. None exist in
  the database. Rewrote §5 and the two affected invariants to match
  `docs/schema.md`, which is generated and therefore true.
- 2026-10-18: found pre-existing DDL drift: the committed `docs/schema.md` had
  `editions_list_idx` in a different position than a clean migration build
  produces. Regeneration now matches.

## Recall
- schema: 2026-10-18 — TASK-DK0003@2026-10-13T04:18:42+00:00 (used; the
  precedence of `DATABASE_DIRECT_URL` over `DATABASE_URL` is exactly the trap
  this slice hit when migrating).
- composition: 2026-10-18 — TASK-0006@2026-10-09T17:49:33+00:00.

## Artifacts
- `backend/migrations/versions/20261018_1200_0006_composer_placement.py`
- `backend/app/models/__init__.py`
- `docs/schema.md` (regenerated, includes a pre-existing index-order drift fix)
- `docs/composer-design.md` §14
- `docs/data-model.md` §5, §8
- `backend/tests/test_schema_invariants.py` (schema-3 section)

## Claims
- kind: command_ran
  command: alembic upgrade head (fresh database) && alembic downgrade 0005 && alembic upgrade head
  result: pass
- kind: command_ran
  command: uv run pytest backend/tests/test_schema_invariants.py -q -m slow
  result: pass (31 passed, 13 of them schema 3)
- kind: command_ran
  command: make verify-fast
  result: pass (415 passed, 6 skipped; svelte-check 0 errors)
- kind: criterion_met
  criterion: A half placement is impossible, not merely unlikely.
  evidence: `edition_items_placement_complete` CHECK; `test_a_half_placement_is_rejected`.
- kind: criterion_met
  criterion: Old editions keep working.
  evidence: every placement column is nullable; `test_a_schema_2_row_with_no_placement_is_accepted`.
- kind: criterion_met
  criterion: The migration is reversible.
  evidence: downgrade/upgrade cycle, then `gen_schema_doc.py --check` reports up to date.

## Blockers
- none. (The `readyz` slow test failed on this machine only because it reads
  `DATABASE_URL` from `.env`, which points at the shared Supabase database; with
  the owner's approval migration 0006 was applied there and `make verify-full`
  now passes end to end: 583 passed, 6 skipped.)

## Terminal Status
- **Current state:** IN_PROGRESS — code and tests pass; awaiting gate.
- **Next action:** slice 3, the layout solve that fills these columns.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
uv run pytest backend/tests/test_schema_invariants.py -q -m slow
uv run python scripts/gen_schema_doc.py --check
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
