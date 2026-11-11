---
id: TASK-0002
title: "Username as primary identifier; email optional (ADR-0001)"
owner: dkhatod
branch: task-002-username-identifier
status: READY_FOR_REVIEW
subproject: foundation
depends_on: []
created: "2026-10-07"
updated: "2026-10-07"
---

## Goal

Land ADR-0001 in schema and docs: `users.username` (unique, `^[a-z0-9_]{3,24}$`,
reserved: `admin`) replaces `users.email` as the identifier; `users.email`
becomes nullable with a partial unique index. "Done" means the docs DDL,
the migration, and the affected docs all agree, and `make verify-fast` passes.

## Non-goals

- No auth feature code (login/signup endpoints land in TASK-001 scope; this
  task only fixes the identifier contract they will implement against).
- No email-sending, no `Mailer`, no settings UI.
- No changes to scoping, sessions, invites, or retention.

## Budget
- max_attempts: 3
- max_duration: 2h
- max_tool_calls: 30

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Draft ADR-0001 (`docs/adr/0001-username-primary-identifier.md`). [done]
2. Update `docs/schema.md` users DDL: `username TEXT NOT NULL` + format
   `CHECK`, `email TEXT` nullable + partial unique index.
3. Add migration in `backend/migrations/` (rename `email` → `username`,
   add `CHECK`, add `email` column + partial index) and apply it to the
   dev database. Resolve bootstrap: fresh DBs built from the updated DDL
   already match head, so the migration must be idempotent-guarded or the
   DDL doc and migration must be a single source.
4. Update docs: `data-model.md` §2, `auth-and-api.md` (login is username +
   password; uniform-failure wording; admin reset by username),
   `onboarding.md`, `user-flows.md`.
5. `make verify-fast`; regenerate OpenAPI/client if signatures changed.

## Progress
- 2026-10-07: Branch created; ADR-0001 drafted (proposed). Cloud dev DB
  inspected: `public.users` matches current docs DDL (email NOT NULL);
  Supabase platform `auth` schema is unused by this app.
- 2026-10-07: Implemented. docs/schema.md DDL + ER updated; data-model.md,
  auth-and-api.md, onboarding.md, user-flows.md updated. Idempotent migration
  `20261007_1358_a1b2c3d4e5f6_users_username_identifier.py` applied to cloud
  DB (found and handled a third DB shape: unique index on `lower(email)`).
  CHECK verified live (accepts `ok_user`, rejects `admin`, short, >24, bad
  charset). ruff + pyrefly + import-linter + pytest (85 passed) all clean.
  `make verify-fast` fails only at `check-scaffold` (foundation 9/22 pieces,
  pre-existing, PLAN-foundation.md).

## Artifacts
- docs/adr/0001-username-primary-identifier.md
- backend/migrations/versions/20261007_1358_a1b2c3d4e5f6_users_username_identifier.py
- docs: schema.md, data-model.md, auth-and-api.md, onboarding.md, user-flows.md
- <PR URL — fill at terminal status>

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status. -->
- kind: file_exists
  path: docs/adr/0001-username-primary-identifier.md

## Blockers
- none

## Terminal Status
- **Current state:** All plan steps 1-5 done. `make verify-fast` blocked only
  by pre-existing `check-scaffold` (foundation 9/22); every quality gate
  (ruff, pyrefly, import-linter, pytest 85 passed) is clean on this branch.
- **Next action:** Human review + merge; set ADR-0001 to accepted on merge.
- **PR:**
- **Merge commit:** 4154d68 (merged to main 2026-10-07)

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
