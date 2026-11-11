---
id: TASK-PG0029
title: "Bind appearance responses to session identity"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "72a8e1e45897d890d68d770342962ac745f3cec7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "backend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Return the session-resolved account identity with each successful appearance read and write.

## Non-goals

No frontend or configuration edits; no prevention of writes already sent with another account's cookie.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The session cookie selects the owner; response identity and preference must share that resolution.
- **Questions asked:** Owner approved a top-level user_id and backend-only scope.
- **Beyond the ask:** Make the unresolved wrong-cookie write limitation explicit and protect the contract with tests.
- **Raw material:** ADR-0063, route, authentication dependency, repository, and endpoint tests.
- **Method and tools:** Test switched session cookies at the endpoint and inspect generated OpenAPI.
- **Independent proof:** Focused backend tests prove identity, persistence isolation, and closed request payloads.
- **Rewritten ask:** Return the session user on appearance reads and writes, test session switches, and document the contract and its limits.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add regression tests for same-request identity and switched sessions.
2. Add the response field and update the OpenAPI and API documentation.
3. Run focused tests and the applicable verification gate; record limitations.

## Progress
- 2026-11-09: Added the agreed response identity, endpoint regression tests, and API documentation.
- 2026-11-09: Owner approved a session-bound write token. Added a precondition, 409 rejection, tests, and contract documentation; no database migration applied.

## Recall
### 2026-11-09T22:29:32+00:00 api: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- backend/app/api/v1/appearance_prefs.py
- backend/tests/test_appearance_prefs.py
- docs/auth-and-api.md and openapi.json

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: uv run pytest backend/tests/test_appearance_contract.py -q
  result: pass, 3 tests including mocked endpoint session switch
- kind: command_ran
  command: make verify-full
  result: failed during verify-fast on quoted test database URL
- kind: command_ran
  command: uv run pytest backend/tests/test_appearance_prefs.py -q -x
  result: blocked by test database configuration and missing appearance_prefs table

## Blockers
- Database integration tests need a migrated disposable PostgreSQL database.
- Frontend must forward and retain the session-bound write token; generated frontend client is out of scope.

## Terminal Status
- **Current state:** Backend identity and write-token contract implemented; real database and full verification blocked.
- **Next action:** Run integration and full verification with a migrated disposable database; coordinate frontend adoption.
- **PR:**
- **Merge commit:**

## Verification

Full gate attempted: `make verify-full`; failed in test setup because the configured test database URL includes literal quotes.
