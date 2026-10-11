---
id: TASK-U0001
title: "signup endpoint"
owner: "unchangingConstant"
branch: ""
base: "6c144dc361fed814a2d8b511108109f60eb97c7c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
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

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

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
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
