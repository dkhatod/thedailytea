---
id: TASK-DK0019
title: "Composer slice 4a: a story splits between blocks"
owner: "Dhruv Khatod"
branch: "feat/composer-split"
base: "1f42a0e"        # stacked on TASK-DK0018
status: READY_FOR_REVIEW
subproject: "composition"
depends_on: ["TASK-DK0015", "TASK-DK0018"]
created: "2026-10-18"
updated: "2026-10-18"
---

## Goal

A story too long for its space can be cut into parts **between blocks** — never
inside a sentence — and the edition can store every part of that story as its
own row. The split is a pure function of (text, capacity, type spec), so the
same story splits the same way everywhere.

## What ships here, and what does not

`split_blocks` is built, tested and **not yet called**: compose still places
whole stories, so this slice changes no output. It exists because 4b cannot be
written without it, and because the database had to accept the second row first.

## Non-goals

- Deciding **where** the tail goes (later section, continuation page, or cut as
  `cut_no_jump_home`). That is 4b, and it is the part that makes the composer a
  global allocator.
- Writing `continues_on_page` / `continued_from_page`. 4b, after the
  destination exists.
- Shrinking by priority, holdovers, filler, the quality gate. Later slices.
- The renderer. It still draws its own page.

## Definition
- **Beyond the ask:** notice that the database forbids the feature the design
  promises. `UNIQUE (edition_id, item_version_id)` makes "one row per page a
  story reaches" impossible, so the key has to change before 4b can be written.
  Planned as one widened key; a widened key turned out to constrain nothing
  (NULLs are distinct), so it landed as two partial unique indexes — see Plan
  divergences. The same reading also showed that `part` alone leaves the
  renderer unable to draw the part, which is why the row now carries its block
  range.
- **Raw material:** `docs/composer-design.md` §8, §12, §14, §17
  (`test_jump_has_home`, `test_no_text_rewritten`); the generated DDL of
  `edition_items` in `docs/schema.md`; ADR-0010's body-block kinds, because a
  block boundary is what a split is allowed to use.
- **Method and tools:** TDD: `backend/tests/test_composition_split.py` first,
  then `backend/app/composition/split.py`. Alembic migration guarded with
  `constraint_exists`, then regenerate `docs/schema.md` from a database at head.
  Slow tests against Postgres in savepoints.
- **Independent proof:** the split's head always measures within its capacity,
  the head ends on a block boundary, head plus tail reconstructs the original
  text, and a single paragraph that cannot fit yields no head rather than a
  cut sentence. The database accepts two parts of one story and rejects the same
  part twice.
- **Rewritten ask:** let a long story continue in another place on the page, and
  make the storage able to say so.

## Budget
- max_attempts: 3
- max_duration: 3h
- max_tool_calls: 60

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Tests first for `split_text`.
2. `backend/app/composition/split.py`.
3. Migration 0007: the unique key becomes `(edition_id, item_version_id, part)`,
   plus `part` presence on a placed row.
4. Regenerate `docs/schema.md`; amend ADR-0013 and `docs/data-model.md`.
5. Slow tests: two parts accepted, the same part twice rejected.
6. `make verify-fast`, then `make verify-full`.

## Plan divergences (found while doing it)

1. **`split_text` became `split_blocks`.** A character cut just after a newline
   measures as an extra blank line, so a `head`/`tail` pair of strings
   disagrees with what prints. The unit of a split is a block, so the function
   takes and returns blocks. The tests moved with it.
2. **The row had to name its text.** `part` and `parts` say *that* a story was
   split, not *where*. Without a stored range the renderer would have to
   re-split at render time, which unfreezes the edition. Migration 0007 adds
   `block_start` and `block_end` (inclusive, over body blocks; the title is not
   one of them because it prints once with part 1).
3. **A widened unique key is not a constraint.** `UNIQUE (edition_id,
   item_version_id, part)` lets rows with a NULL `part` repeat, because SQL
   treats NULLs as distinct, so every pre-split placement could appear twice.
   The migration uses two partial unique indexes instead: one `WHERE part IS
   NULL` (the old one-row-per-item rule) and one `WHERE part IS NOT NULL`.
4. **The block range is already written.** Slice 3 composed whole stories with
   `part=1, parts=1`; compose now also writes `0 .. len(body blocks) - 1` (and
   NULL when an item has no body blocks), so no later slice backfills.

## Progress
- 2026-10-18: task opened; branch `feat/composer-split` off `1f42a0e`.
- 2026-10-19: tests written first (red), `app/composition/split.py` written
  (11 pass in 0.09s).
- 2026-10-19: migration 0007 (block range + two partial unique indexes),
  applied, downgraded and re-applied on the local database; `docs/schema.md`
  regenerated; ADR-0013 clause 11 and `docs/data-model.md` §5 amended.
- 2026-10-19: four slow invariant tests added (two parts accepted, same part
  twice rejected, a split part must name its blocks, a range cannot run
  backwards); 35 slow invariant tests pass.
- 2026-10-19: compose writes the whole-story range; a slow compose test asserts
  `block_start, block_end == (0, 0)` for a one-paragraph story.
- 2026-10-19: migration applied to the shared Supabase database by explicit
  owner approval, so the readiness test stops reporting a head mismatch.
- 2026-10-19: `gen_schema_doc.py` run against that shared database reverted a
  correct line — its `users_username_format` check still carries migration
  0003's pre-fix maximum length. The doc was regenerated from the local
  database built by the migrations, which is the only honest reference.
- 2026-10-19 (owner follow-up): both drifts repaired on the instance, not left
  alone. The username constraint was restored to 0003's upgrade form
  (`{3,}`), and a second drift was found and fixed: this migration had been
  applied to the shared database in its *first* shape (one widened unique
  constraint) and then edited, so the instance, the local database and
  `docs/schema.md` all carried a `UNIQUE (edition_id, item_version_id, part)`
  that the final migration does not create. Both databases now produce
  byte-identical DDL from `gen_schema_doc.py`, and `--check` passes against
  each.

## Recall
- composition: 2026-10-18 — TASK-DK0018@2026-10-18 (the solve this extends).
- schema: 2026-10-19 — TASK-DK0017@2026-10-18 (the placement schema this
  widens), plus this task's four captures (a part must name its text; a widened
  unique key on a nullable column constrains nothing; the schema doc must come
  from a database built by the migrations; splitting block lists removes the
  boundary-bug class).

## Artifacts
- `backend/app/composition/split.py`
- `backend/tests/test_composition_split.py`
- `backend/migrations/versions/20261019_0900_0007_edition_item_parts.py`
- `docs/schema.md` (regenerated)
- `docs/adr/0013-composer-engine.md` (amended)
- `docs/data-model.md`

## Claims
- kind: command_ran
  command: uv run pytest backend/tests/test_composition_split.py -q
  result: 11 passed in 0.09s
- kind: command_ran
  command: uv run pytest backend/tests/test_schema_invariants.py -q -m slow
  result: 35 passed in 1.32s
- kind: command_ran
  command: uv run alembic downgrade 000000000006 && uv run alembic upgrade head
  result: re-applied cleanly on the local database
- kind: command_ran
  command: uv run python scripts/gen_schema_doc.py --check (local database at head)
  result: docs/schema.md is up to date
- kind: command_ran
  command: make verify-fast
  result: 450 passed, 6 skipped, 175 deselected; svelte-check 0 errors, 0 warnings
- kind: command_ran
  command: uv run pytest -q -m slow
  result: 175 passed, 456 deselected
- kind: command_ran
  command: make verify-full
  result: passed (gate ran it before setting READY_FOR_REVIEW)

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW
- **Next action:** 4b resolves where a tail goes (continuation page or later
  section, else `cut_no_jump_home`) and writes the jump pointers, which is when
  `split_blocks` starts being called by compose.
- **PR:**
- **Merge commit:**

## Verification

``` bash
uv run pytest backend/tests/test_composition_split.py -q
uv run pytest backend/tests/test_schema_invariants.py -q -m slow
uv run python scripts/gen_schema_doc.py --check
make verify-fast
```
