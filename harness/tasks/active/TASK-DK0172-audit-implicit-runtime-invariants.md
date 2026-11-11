---
id: TASK-DK0172
title: "Audit implicit runtime invariants"
owner: "Dhruv Khatod"
branch: ""
base: "fcebb8855f185c1a18cfdabc0d1f6fb1833952d1"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-07"
updated: "2026-11-07"
---

## Goal

Produce a repo-wide inventory of runtime-critical invariants the application depends on but does not explicitly document or enforce at their point of use. Each finding will cite its evidence, impact, existing guardrails, and a practical verification or enforcement path.

## Non-goals

Do not change application code. Do not claim exhaustive coverage of non-runtime concerns such as UX taste or performance assumptions unless they affect correctness or safety. Do not treat uncommitted changes as authored by this audit.

## Definition
- **Beyond the ask:** Separate real uncovered invariants from assumptions that are already documented or enforced, and prioritize findings by failure impact.
- **Raw material:** Source code, schemas/migrations, endpoint and worker call paths, tests, docs, and the current working diff; trace across frontend/API/database/job boundaries.
- **Method and tools:** Repository-wide searches, call-site tracing, test/schema review, and targeted inspection of relevant documentation. Record file and symbol/line evidence and distinguish observed facts from inference.
- **Independent proof:** A reviewer can follow each cited code path and confirm that the claimed assumption lacks an explicit check, contract, or test in the relevant boundary.
- **Rewritten ask:** Audit runtime-critical paths across the app and list every supported-by-evidence invariant that the app relies on but does not explicitly reference or enforce, with location, impact, guardrail gap, and suggested proof.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Map system boundaries and current documented invariants; note pre-existing worktree changes.
2. Trace high-risk paths across API, services/repos, workers/jobs, DB, plugins, and frontend; record only evidence-backed gaps.
3. Cross-check findings against docs/tests and return a prioritized inventory with coverage limits.

## Progress
- Owner confirmed runtime-critical scope, and asked to fix only findings outside unfinished work.
- Traced job claims, composition, source secrets, highlight selection/rendering, auth and API boundaries. Documented UTF-16 highlight offsets and the shared, stable source-secret key requirement. Left the in-progress duplicate-release and job-lifecycle work untouched.
- Repo-wide exhaustive coverage remains unproven; further audit is needed.

## Recall
### 2026-11-07T21:08:47+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-07T21:13:52+00:00 rendering: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-07T21:13:52+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-07T21:20:24+00:00 auth: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/data-model.md`: persisted highlight offset units and range semantics.
- `docs/testing-and-deployment.md`: source-secret key consistency and recovery.

## Claims
- kind: file_exists
  path: docs/data-model.md
- kind: file_exists
  path: docs/testing-and-deployment.md

## Blockers
- Exhaustive repo-wide audit is not yet proven. Existing uncommitted work overlaps some findings and is outside the owner's approved fix scope.

## Terminal Status
- **Current state:** In progress; documentation findings recorded, audit incomplete.
- **Next action:** Continue tracing unreviewed runtime paths without modifying unfinished work.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
