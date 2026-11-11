---
id: TASK-U0002
title: "login and logout endpoints"
owner: "unchangingConstant"
branch: "ISSUE#7"
base: "3e9f7209295e20a11e20397f6e98d4f10380d0f5"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-11"
updated: "2026-10-12"
---

## Goal

`POST /v1/login` opens a server-side session in an HttpOnly, SameSite=Lax
cookie. `POST /v1/logout` revokes it on the server. Sessions end after
inactivity and after an absolute maximum.

## Non-goals

Editions and settings routes, `GET /v1/me`, the `current_user` dependency, and
the "logged-out user cannot read / other user's resource is 404" criterion (no
such routes exist yet; ADR-0007 "Deferred"). Session list and revoke routes.
Change password. A frontend logout button.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Login service, `UserRepository.get_account`, dummy-hash path.
2. Login throttle (`login_ip`, `login_user`) on `auth_throttle`.
3. Origin dependency and `ALLOWED_ORIGINS`.
4. Routes, cookie helpers, tests, ADR-0007.

## Progress
- 2026-10-12: Implemented. Slow suite passes against the test database.
  `openapi.json` and `export_openapi.py` do not exist in the repo, so
  `make docs-openapi` fails before and after this change; not addressed.
- 2026-10-12: Reviewed on `review-issue-7`. Three tests scoped to the test
  user (they asserted on the whole `sessions` table and failed on a dirty
  DB); three verification tests added (cross-user session fixation,
  XFF last-entry throttle key, username key case/padding). Merged as PR #25.
  Test commit on main: `b11407e`.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- ADR: `docs/adr/0007-login-logout.md`
- Code: `backend/app/services/login.py`, `backend/app/api/v1/auth.py`, `backend/app/api/deps.py`
- Tests: `backend/tests/test_login_db.py`, `backend/tests/test_login_origin.py`
- Frontend: `frontend/src/routes/login`, `frontend/src/routes/home`, `frontend/src/lib/server/api.ts`
- PR: opened by the owner after push.

## Claims
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: command_ran
  command: uv run pytest backend -m slow
  result: pass
- kind: file_exists
  path: backend/app/services/login.py
- kind: file_exists
  path: docs/adr/0007-login-logout.md
- kind: criterion_met
  criterion: Login creates a server-side session in an httpOnly, SameSite=Lax cookie.
  evidence: test_login_sets_a_server_side_session_in_a_hardened_cookie
- kind: criterion_met
  criterion: Logout revokes it on the server.
  evidence: test_logout_revokes_the_session_on_the_server
- kind: criterion_met
  criterion: Sessions expire after inactivity and after an absolute maximum.
  evidence: test_session_expires_after_inactivity, test_session_expires_at_the_absolute_maximum_even_if_active
- kind: criterion_not_met
  criterion: A logged-out user cannot read any edition or settings page, and another user's resource returns 404.
  evidence: deferred by the owner; no edition or settings routes exist (ADR-0007 "Deferred")

## Blockers
- none

## Terminal Status
- **Current state:** Done, except the deferred criterion. Verified with `make verify-fast` and the slow suite. Frontend checked by curl, not in a browser or Playwright. Reviewed; three fragile tests fixed and three verification tests added.
- **Next action:** Build `current_user` and the 404 tests with the first edition or settings route.
- **PR:** #25, merged.
- **Merge commit:** `ea9dcce`

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
