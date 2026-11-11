---
id: TASK-DK0024
title: "Reader slice R3a: a mark in the margin is stored"
owner: "Dhruv Khatod"
branch: "feat/reader-shell"
base: "211155d9c181ff0d84bafc1ef2915cee6f1dc272"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0023"]        # e.g. ["TASK-041"]
created: "2026-10-18"
updated: "2026-10-31"
---

## Goal

A reader can mark a range of an item's text and attach a note, and that mark
belongs to them: `item_highlights` is anchored to one body block plus character
offsets (never a document offset), carries the quoted text, is scoped to the
session's user, and joins the retention registry so a marked version is never
pruned. Four routes: list by item version, create (idempotent on the range),
edit, delete. `docs/schema.md`, OpenAPI and the generated client are regenerated.

## Non-goals

- No overlay UI. Drawing the reader and the selection affordance is R3b, split
  off so a half-built reading surface never blocks review of the storage.
- No read state (R4).
- No clearing a note: `PATCH` can set one, not remove it. That is a deliberate
  limit of this slice, recorded rather than discovered.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** make the mark survive everything around it. It stores the
  quote alongside the offsets, so a re-render cannot lose it; it refuses an empty
  or inverted range and an unknown colour at the edge *and* in the database; and
  it registers with retention so pruning the pool cannot delete a reader's note.
  A repeated selection returns the existing mark (200) instead of duplicating or
  failing (201).
- **Raw material:** `docs/adr/0014-reader-state.md` (the key decision and why not
  a document offset), `docs/reader-rebuild-design.md` (Stories and annotations), the block-range reasoning
  in ADR-0013 §11, `docs/schema.md` for the real column names
  (`item_versions.fetched_at`, not `created_at`), and
  `backend/app/repositories/profiles.py` for the scoping pattern.
- **Method and tools:** test-first in pytest against the real database
  (`backend/tests/test_highlights.py`, written red first); Alembic 0009 with
  `_guards`; core value type in `app/core/highlights.py` so the three layers that
  need it may all import it; `scripts/gen_schema_doc.py` and `make docs-openapi`.
- **Independent proof:** 10 pytest cases including another reader seeing nothing
  and getting 404 on edit and delete, the range/colour rejections, idempotent
  create, and the retention registry; `make verify-fast` exit 0.
- **Rewritten ask:** store a reader's highlight of an item's text, scoped to them,
  validated, idempotent, and never pruned, with the docs regenerated.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `backend/tests/test_highlights.py` first.
2. Migration 0009 `item_highlights`, retention registry entry, core value type.
3. Repository, service, schema, routes; register the router.
4. Regenerate `docs/schema.md`, `openapi.json`, the generated client.
5. `make verify-fast`.

## Progress
- 2026-10-18: written red first, then four of my own mistakes, each caught by a
  check rather than by me: `seed_item` returns both the item and its version (I
  passed a tuple into a query), `item_versions` has `fetched_at` not
  `created_at`, `Result.rowcount` needs the `rowcount()` helper, and the teardown
  violated `sources_user_id_fkey` because that FK does not cascade — which left
  the shared session aborted and would have leaked rows into later runs.
- 2026-10-18: ruff then refused my f-string SQL in the test sweep (S608). The
  sweep takes the created ids as parameters now, so no statement is built from a
  string.
- 2026-10-18: migration 0009 applied to the local test database; schema doc,
  OpenAPI and client regenerated; `make verify-fast` exit 0.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Claims
- Another reader's mark is invisible in a list and 404 on edit and delete; the
  answer never distinguishes "forbidden" from "absent".
- A mark stores its quote, its block index and its offsets, and lists back intact.
- Range and colour are refused at the edge (4 parametrised 422 cases) and again
  by CHECK constraints in the database.
- The same range twice is one mark: `201` then `200`, one row.
- A marked version cannot be pruned: `item_highlights` is in
  `RETENTION_REGISTRY`, and the registry's two tests enforce it.
- 10 pytest cases pass; `make verify-fast` exits 0 (454 pytest, svelte-check 0
  errors, import-linter 5 kept / 0 broken).
- NOT claimed: any UI. Nothing draws a highlight yet.

## Artifacts
- `backend/migrations/versions/20261021_0900_0009_item_highlights.py`
- `backend/app/core/highlights.py`, `app/repositories/highlights.py`,
  `app/services/highlights.py`, `app/schemas/highlights.py`,
  `app/api/v1/highlights.py`
- `backend/tests/test_highlights.py`
- `docs/schema.md`, `openapi.json`, `frontend/src/lib/api/generated/client.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW
- **Next action:** R3b, the overlay that lets a reader select text and mark it.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
