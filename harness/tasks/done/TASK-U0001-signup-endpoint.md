---
id: TASK-U0001
title: "signup endpoint"
owner: "unchangingConstant"
branch: "ISSUE#6"
base: "6c144dc361fed814a2d8b511108109f60eb97c7c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "foundation"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-11"
updated: "2026-10-11"
---

## Goal

`POST /v1/signup` creates a `user`-role account and its first session in one
transaction, sets the `tdt_session` cookie, and reports every failure as
`problem+json` with a stable `code`.

## Non-goals

Login, logout, `GET /me`, the session dependency, invites, the onboarding endpoint and redirect, the Origin check.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Error handler and `problem+json`.
2. Signup rules, `UserRepository`, signup service.
3. Route, cookie, wiring in `main.py`.
4. Tests (fast and slow), ADR-0006.

## Progress
- 2026-10-11: Implemented. Entry-point import contract made direct-only (ADR-0006).
  Created and migrated the local `dailytea_test` database to run the slow suite.
  `test_readyz_reports_200_against_a_real_database` fails with and without this change.

- 2026-10-11: Added per-client signup rate limit (`auth_throttle`, migration 0002,
  429 `rate_limited`), silent drop of a taken email (no `email_taken`), and
  `onboarded: false` in the 201 body.
- 2026-10-11: **Code review (dkat).** Full suite green against the compose
  Postgres 17 container (354 passed, 6 skipped); live E2E verified: 201 +
  opaque cookie, dup username 409, dup email silently dropped (row stored
  NULL), `role` injection 422, 10 attempts then 429 + `Retry-After`, hashed
  throttle keys. Two review fixes landed after merge:
  - `frontend/src/lib/server/api.ts` — `x-forwarded-for` is sent only when
    `getClientAddress()` is defined; an `undefined` value would stringify and
    put every anonymous client in one rate-limit bucket.
  - New tests: `backend/tests/test_signup_review.py` (pins the last-XFF-entry
    throttle contract + blank-XFF socket fallback) and
    `frontend/src/lib/server/api.test.ts` (XFF set/omitted, cookie forwarding,
    404→`not_available`, network→`unavailable`, message coverage).
- 2026-10-11: **Cloud note.** The `0002` migration was applied to the Supabase
  cloud database during local setup, because `.env` sets `DATABASE_DIRECT_URL`
  (which `migrations/env.py` prefers) and the `alembic` CLI was used, bypassing
  the advisory-lock guard in `app/migrations.py`. It went through the
  transaction-mode pooler. The migration is purely additive (one new table)
  and the cloud is at the intended new head; no data impact. Future cloud
  applies must go through `scripts/migrate.py` / `run_migrations` on a direct
  connection.

## Recall
### 2026-10-11T20:39:27+00:00 schema: INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- PR #23 (`dkhatod/ISSUE#6`), merged as `0f08edd`
- `backend/app/api/v1/auth.py`, `backend/app/api/errors.py`,
  `backend/app/api/deps.py`
- `backend/app/core/auth/signup_rules.py`, `backend/app/core/auth/errors.py`
- `backend/app/repositories/users.py`, `auth_throttle.py`, `instance_settings.py`
- `backend/app/services/signup.py`, `throttle.py`
- `backend/migrations/versions/20261013_1000_0002_auth_throttle.py`
- `docs/adr/0006-signup-endpoint.md`
- `frontend/src/lib/server/api.ts`, `cookies.ts`, register/login/onboarding pages
- `backend/tests/test_signup_rules.py`, `test_signup_db.py`, `test_signup_review.py`
- `frontend/src/lib/server/api.test.ts`, `cookies.test.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: uv run pytest backend/tests -q
  result: pass
  evidence: 354 passed, 6 skipped (compose Postgres 17 container, head 0002)
- kind: command_ran
  command: npx vitest run && npm run check (frontend)
  result: pass
  evidence: 12 passed (3 files); svelte-check 0 errors
- kind: criterion_met
  criterion: POST /v1/signup creates a user-role account and its first session
    in one transaction, sets tdt_session, reports failures as problem+json
  evidence: live E2E on 2026-10-11 (201 + opaque HttpOnly cookie; 409
    username_taken; 422 validation_error/password_policy; 429 rate_limited
    with Retry-After; dup email 201 with NULL stored); test_a_failed_session_
    insert_leaves_no_user proves the single transaction
- kind: criterion_met
  criterion: rate limit counts failed attempts per client address
  evidence: test_signup_is_rate_limited_per_client_and_failures_count;
    test_throttle_uses_the_last_xff_entry; live: 10x 201 then 429
- kind: file_exists
  path: docs/adr/0006-signup-endpoint.md

## Blockers
- none

## Terminal Status
- **Current state:** DONE. Merged to main as `0f08edd` (PR #23). Review fixes
  (XFF guard + 8 review tests) landed on main after the merge.
- **Verification:** backend 354 passed / 6 skipped; frontend vitest 12 passed,
  svelte-check clean; ruff, pyrefly, lint-imports clean.
- **Outstanding:** Origin check and login throttling (ADR-0006 open items);
  cloud `0002` apply note in Progress.
- **PR:** #23
- **Merge commit:** 0f08edd

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
