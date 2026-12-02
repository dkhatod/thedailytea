---
id: TASK-PG0017
title: "Fix backend editor type errors"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "72a8e1e45897d890d68d770342962ac745f3cec7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "backend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Resolve the backend errors reported by Zed's type checker without changing runtime behavior.

## Non-goals

Do not change backend behavior, layer contracts, or unrelated warnings.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Red folders reflect editor type errors; preserve behavior and public contracts.
- **Questions asked:** Owner requested fixing the reported errors; one reasonable approach is to repair annotations.
- **Beyond the ask:** Confirm editor errors and project checks both pass, avoiding diagnostic suppression. Depth fits this routine typing change.
- **Raw material:** Zed diagnostics, flagged code, existing type-check configuration and tests.
- **Method and tools:** Add correct types or fix tests' type inference, then run diagnostics, lint and tests.
- **Independent proof:** Refreshed editor diagnostics and repository verification.
- **Rewritten ask:** Fix backend editor type errors without behavior changes and prove the errors are resolved.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect and correct errors in application and test files without changing contracts.
2. Refresh diagnostics and run focused checks.
3. Run full prescribed gate and record blockers. Changes are small and do not grow existing modules.

## Progress
- 2026-11-09: Owner requested fixes for backend editor errors.

## Recall
### 2026-11-09T04:58:19+00:00 api: none
### 2026-11-09T04:58:19+00:00 testing: RULE-015, RULE-014, RULE-012, RULE-007, RULE-005
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/api/deps.py`, `backend/app/services/account.py`, `backend/app/export_openapi.py`.
- `backend/tests/test_migrate.py`, `backend/tests/test_account.py`, `backend/tests/test_notebook_prefs.py`, `backend/tests/test_weather_prefs.py`.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: Zed project diagnostics
  result: 0 errors; warnings remain.
- kind: command_ran
  command: Focused migration and account password tests
  result: 19 passed; account tests also passed with a valid test database URL override.
- kind: command_ran
  command: uv run harness/bin/harness.py task update TASK-PG0017 --status READY_FOR_REVIEW
  result: failed in backend test setup; local test database URL has literal quotes. Ruff and project Pyrefly passed before tests.
- kind: criterion_met
  criterion: No backend editor type errors.
  evidence: Refreshed project diagnostics.

## Blockers
- `make verify-fast` stops in backend fixture setup because the local test database URL contains literal quote characters.

## Terminal Status
- **Current state:** IN_PROGRESS; project gate blocked by test database URL.
- **Next action:** Correct local test database URL and rerun the gate.
- **PR:** Not requested.
- **Merge commit:** None.

## Verification

``` bash
make verify-fast
```
