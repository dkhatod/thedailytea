---
id: TASK-DK0026
title: "Reader slice R4a: what of today has been read"
owner: "Dhruv Khatod"
branch: "feat/reader-shell"
base: "8a6283ac76077330b5d9cda91f83a64dd81ee8e9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0025"]        # e.g. ["TASK-041"]
created: "2026-10-18"
updated: "2026-10-31"
---

## Goal

Read state exists for a reader, per edition: `item_reads` keyed
`(user_id, edition_id, item_id)`, marking idempotent, unmarking possible, an item
that is not on that edition unmarkable, another reader's edition 404, and the
table deliberately absent from the retention registry because it must not pin
text. The edition read also exposes `item_id`, without which nothing on the
client can key read state.

## Non-goals

- No frontend: unread marks in the contents list and resume-at-first-unread are
  R4b. This slice is the storage and the API, split so neither half blocks the
  other's review.
- No retention sweeper for `item_reads`: it cascades with the edition.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** make the scoping a property of the statement, not of a
  check that can race: marking inserts by selecting from `edition_items`, so an
  item that is not on the reader's edition cannot be recorded even if two writes
  arrive at once.
- **Raw material:** ADR-0014 (why read state is keyed by edition and is not
  `profile_item_seen`), `docs/data-model.md` §5, `docs/schema.md` for the real
  columns (`edition_items` has `item_version_id`, NOT `item_id`), and
  `backend/tests/test_compose_service.py` for the compose call the test needs.
- **Method and tools:** test-first in pytest against a *composed* edition;
  Alembic 0010 with `_guards`; an explicit-symbol service import (aliased, so a
  handler name cannot shadow it); `scripts/gen_schema_doc.py` and
  `make docs-openapi`.
- **Independent proof:** 6 pytest cases including another reader's edition being
  404, an item not on the edition being unmarkable, and the retention set not
  containing `item_reads`; `make verify-fast` exit 0.
- **Rewritten ask:** store and serve what a reader has read of one edition,
  scoped, idempotent, and without pinning any text.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1.
2.
3.

## Progress
- 2026-10-18: written first; then four real errors, each found by a check:
  `edition_items` has no `item_id` (it must be joined through `item_versions`),
  the sweep left `items` pinned by `profile_item_seen`, then `sources` pinned by
  `profile_sources`, then `users` pinned by `profiles`. Each one aborted the
  shared session and would have leaked rows into later runs.
- 2026-10-18: `from app.services import reads as read_service` was refused by the
  import resolver; explicit symbol imports, aliased so a handler name cannot
  shadow them, were accepted. That is now the second time a package-attribute
  import failed where an explicit symbol import worked.
- 2026-10-18: migration 0010 applied to the local test database; schema doc,
  OpenAPI and client regenerated; `make verify-fast` exit 0.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Claims
- Read state is per edition and per item, and does not pin text: the test asserts
  `item_reads` is absent from `RETENTION_REGISTRY`.
- Marking twice is one row, and unmarking empties the set (tests).
- An item that is not on the edition is 404, and so is another reader's edition;
  the insert selects from `edition_items`, so the scoping is the statement.
- `GET /v1/editions/{id}` now returns `item_id` per row, which read state needs
  and the API previously did not expose.
- 6 pytest cases pass; `make verify-fast` exits 0 (454 pytest, svelte-check 0
  errors, import-linter 5 kept / 0 broken).
- NOT claimed: any frontend. The contents list does not show unread marks yet and
  the reader does not resume yet.

## Artifacts
- `backend/migrations/versions/20261022_0900_0010_item_reads.py`
- `backend/app/repositories/reads.py`, `app/services/reads.py`,
  `app/schemas/reads.py`, `app/api/v1/reads.py`
- `backend/tests/test_reads.py`
- `backend/app/api/v1/editions.py`, `app/schemas/editions.py` (`item_id`)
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
- **Next action:** R4b: unread marks in the contents list, and resume on the
  group holding the first unread item.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
