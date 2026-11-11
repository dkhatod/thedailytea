---
id: TASK-DK0125
title: "Safe job failure diagnostics"
owner: "Dhruv Khatod"
branch: ""
base: "279587abb53f49c2b92548cdf48102727995d7ff"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "foundation"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-04"
updated: "2026-11-04"
---

## Goal

Make failed paper jobs discoverable and diagnosable with safe structured logs and a bounded user-scoped failure API.

## Non-goals

Failure-notice UI, external alerting, acknowledgements, retry management, and raw exception messages.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** External monitoring, notifications, and a full job management UI are out of scope.
- **Raw material:** Worker and logging implementation, job schema, scoping and privacy invariants, and the reported failure logs.
- **Method and tools:** Follow the agreed design in `docs/job-failure-observability-design.md`; use test-first development and existing standard-library logging.
- **Independent proof:** Automated worker, log privacy, API scoping and full verification gates.
- **Rewritten ask:** Provide safe operator diagnostics and bounded account-scoped recent paper job failures, then investigate the reported compose failure.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Test `backend/app/main.py` JSON formatting with an exception containing private content and a credential passed as a formatted argument; add safe frame and redaction handling.
2. Test worker compose failure handling in `backend/app/worker.py`; add structured job lifecycle events with safe fields and preserve job error codes.
3. Test authenticated, bounded, user-scoped failure discovery in `backend/tests/test_edition_api.py`; implement a scoped query and typed endpoint, regenerate OpenAPI and frontend types.
4. Document operator diagnostics, run required verification, and investigate the reported compose failure without logging private data.

The existing `main.py` owns both application construction and logging. Split logging only if necessary to implement the feature; avoid broad refactoring during this incident.

## Progress
- 2026-11-04: Owner chose safe diagnostics and recent user-scoped failure discovery; failure UI and external alerts are out of scope.
- 2026-11-04: Applied migration 000000000015 with owner approval; composition for the affected paper succeeded in a rolled-back verification transaction.

## Recall
### 2026-11-04T01:47:32+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-04T01:47:32+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-04T01:47:33+00:00 testing: RULE-012, RULE-007, RULE-005, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/job-failure-observability-design.md`
- Backend logging, worker, job API and tests; generated OpenAPI artifacts.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-full
  result: pass (exit 0; 1017 fast tests, 436 slow tests, 1117 frontend unit tests, 422 browser tests; 6 skipped)
- kind: criterion_met
  criterion: Job failures carry safe diagnostics and a bounded account-scoped failure list.
  evidence: backend/tests/test_worker_observability.py, backend/tests/test_main.py, backend/tests/test_edition_api.py

## Blockers
- none

## Terminal Status
- **Current state:** Ready for review after recorded full gate.
- **Next action:** Review the committed change.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-full # exit 0; full gate reused with --skip-verify
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
