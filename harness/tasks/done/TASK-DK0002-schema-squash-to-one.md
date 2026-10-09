---
id: TASK-DK0002
title: "schema: squash to one baseline with the long-term review fixes"
owner: "Dhruv Khatod"
branch: "task-dk0002-schema-squash"
base: "3a56e5bd622aef0595fdb64ca11a7c2574fe9046"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "foundation"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-0006"]
created: "2026-10-09"
updated: "2026-10-09"
---

## Goal

Collapse the migration chain (`a1b2c3d4e5f6`..`d10d0e1f2a3b`, 13 files) into one
clean baseline, and fold in the long-term schema review fixes. Done means:

1. One Alembic revision builds the whole schema on an empty database.
2. A database built from the squashed baseline differs from the `d10` schema
   *only* by the listed intended changes (verified by diffing `pg_dump`
   output).
3. `make verify-fast` passes at the new single head.
4. `docs/schema.md` section 3 is regenerated from the new head; the invariants
   in `docs/data-model.md` match the DDL; ADR-0003's now-false claim about
   `ON DELETE SET NULL` is corrected.

## Non-goals

- No new tables, no dropped tables. The 19 domain tables stay.
- No application code (`app/services/`, composer, retention job) beyond what
  already exists. This task is DDL, docs and tests.
- No touch of the remote Supabase cloud database. It is empty and stays at
  `d10` until the operator resets it (see Blockers).
- No change to the frontend or the API surface.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

### Schema fixes folded into the baseline

| Tag | Fix |
| --- | --- |
| F1 | `invites.created_by`/`used_by` -> nullable, `ON DELETE SET NULL`; tombstone-safe pairing CHECK |
| F2 | Composite `ON DELETE SET NULL (col)` FKs on the 3 remaining single-column edges (PG15+) |
| F3 | Documented retention matrix for the append-only tables; `profile_item_seen` prune as off-by-default insurance |
| F4 | `sources` config-hash unique becomes total (no `WHERE archived_at IS NULL`) |
| F5 | `canonical_url_version`, `content_hash_version`, generated `schedule_schema` |
| F6 | `set_updated_at()` trigger on the mutable tables |
| F7 | `UNIQUE (edition_id, item_version_id)` on `edition_items` |
| F8 | JSONPath CHECK on the `reasons` shape (verified on PG17) |
| F9 | `source_state` tenancy wording |
| small | position/number/counter guards; `jsonb_typeof = 'object'` guards; `jobs` stale-running index |

### Steps

1. Write `backend/migrations/versions/..._initial_schema.py` (single revision,
   `down_revision = None`), then delete the 13 predecessor files.
2. Point `scripts/check_scaffold.py` at the new baseline filename.
3. Fresh-DB check: apply the baseline to a scratch database, dump it, and diff
   against the `d10` dump. Confirm only the intended changes.
4. Recreate local `dailytea` and `dailytea_test` at the new head.
5. Regenerate `docs/schema.md` section 3; update `docs/data-model.md`,
   `docs/extension-seams.md`, `docs/adr/0003`, and add an ADR for this change.
6. `make verify-fast`.

## Progress
- 2026-10-09: task created. Decisions from the review: squash; keep
  `profile_item_seen` forever by default with a documented prune; add derived
  version stamps now.
- 2026-10-09: wrote the single baseline
  (`20261012_1200_0001_initial_schema.py`, revision `000000000001`), deleted
  the 13-file chain, repointed `scripts/check_scaffold.py`.
- 2026-10-09: **fresh-DB diff against `d10`.** Built a scratch database from the
  baseline, dumped it, and diffed against the `d10` dump. Every hunk is one of
  the intended F1-F9 changes (plus cosmetic column reordering); no unintended
  difference.
- 2026-10-09: **the tests found a bug in my own fix.** The first F1 CHECK,
  `(used_by IS NULL) = (used_at IS NULL)`, is violated by the
  `ON DELETE SET NULL` action itself: deleting the user sets `used_by` NULL
  while `used_at` is set. The test asserted the delete would succeed and
  failed. Corrected to the one-directional
  `used_by IS NULL OR used_at IS NOT NULL`, which forbids the unreachable state
  and allows the tombstone.
- 2026-10-09: **falsifiability proven.** Disabling the `updated_at` trigger makes
  the trigger test fail (1 failed); replacing the composite
  `edition_cuts.item_version_id` FK with a single-column one makes the
  cross-tenant test fail (1 failed). Both restored; the test DB dump then equals
  a fresh baseline dump.
- 2026-10-09: **docs.** `docs/schema.md` section 3 regenerated; section 2 ER
  diagram corrected (`source_state`, frozen column names, version columns);
  `docs/data-model.md` (all-edges composite, retention matrix, derived-version
  rule, `source_state` exception, invites deletion); `docs/extension-seams.md`;
  `docs/adr/0003` marked superseded in part; new `docs/adr/0005`.
- 2026-10-09: **result.** `make verify-fast` green (270 passed, 6 skipped).
  Full suite green (325 passed, 6 skipped).

## Recall
### 2026-10-09T00:00:00+00:00 schema: none (see harness-local inbox; migration drift lessons)
<!-- `harness recall --domain D --for TASK-DK0002` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/migrations/versions/<baseline>.py`
- `docs/adr/0005-*.md`
- refreshed `docs/schema.md` section 3

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
  evidence: 270 passed, 6 skipped; ruff, Pyrefly, import-linter, seam gate, scrub, schema-doc check, svelte-check all green
- kind: command_ran
  command: uv run pytest backend/tests harness/tests -q
  result: pass
  evidence: 325 passed, 6 skipped (slow suite included)
- kind: criterion_met
  criterion: one Alembic revision builds the whole schema
  evidence: fresh DB at scratch reached revision 000000000001; only migration in versions/
- kind: criterion_met
  criterion: squashed baseline differs from d10 only by the intended changes
  evidence: normalized pg_dump diff (harness-local/scratch/schema.diff); every hunk is F1-F9
- kind: criterion_met
  criterion: invariant tests bite
  evidence: disabled updated_at trigger -> 1 failed; single-column FK -> 1 failed; both restored
- kind: file_exists
  path: backend/tests/test_schema_invariants.py
- kind: file_exists
  path: docs/adr/0005-baseline-squash-and-invariant-fixes.md

## Blockers
- The remote Supabase cloud database is at `d10d0e1f2a3b`, a revision that no
  longer exists after the squash. It is empty; the operator must drop and
  re-create `public` (or `alembic stamp`/reset) before the next cloud apply.
  Out of scope here because this task does not connect to the cloud.

## Terminal Status
- **Current state:** DONE. Merged to main (fast-forward) at `e941695`.
- **Scope:** One baseline (`000000000001`) replaces the 13-file chain. F1-F9
  folded in. Follow-up review found and fixed `jobs.result json` -> `jsonb`
  (`7e3b609`); retention registry gained the missing `invites` row (`e941695`).
- **Verification:** `make verify-fast` green. Full pytest suite green (327 passed).
- **Outstanding (manual):** reset the remote Supabase database (it is empty)
  before the next cloud apply, because `d10d0e1f2a3b` no longer exists.

## Verification

``` bash
make verify-fast
```
