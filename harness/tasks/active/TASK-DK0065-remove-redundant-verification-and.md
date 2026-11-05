---
id: TASK-DK0065
title: "Remove redundant verification and use proportionate review gates"
owner: "Dhruv Khatod"
branch: ""
base: "596aa98c1488816347c0ba48587cb4d4bf5de13c"
status: IN_PROGRESS
subproject: ""
depends_on: []
created: "2026-10-29"
updated: "2026-10-29"
---

## Goal
Run every full-verification suite once, avoid browser installation during routine tests, and use proportionate review checks while retaining complete pre-merge verification. Measure actual timings without promising a speedup.

## Non-goals
No application behavior changes beyond the explicitly approved synthetic fixture-contact replacement; no fewer assertions/browser coverage, automatic change-classification framework, new dependencies, speculative caching/sharding, killing an unrelated server, commits, or PRs. Scrub detection policy must not be weakened.

## Definition
- **Beyond the ask:** Preserve failure propagation and full coverage; prove command orchestration without repeatedly spending eight minutes; preserve unrelated staged and working-tree changes.
- **Raw material:** Current Makefile, frontend/package.json, setup scripts, CI workflows, harness gate configuration/tests and actual AGENTS.md files. User reports an approximately eight-minute full gate. Existing full-gate log shows a localhost:4173 collision, not an E2E assertion verdict.
- **Method and tools:** Terra implements with focused regression tests and existing tools; Sol owns consequential decisions and acceptance. Inspect the actual command graph and setup/CI consumers before changing shared scripts.
- **Independent proof:** Failing-then-passing focused tests prove once-only suite execution and failure propagation; applicable setup/CI checks show browser provisioning remains available; fast checks and measured phase timings document actual scope. Full pre-merge verification remains mandatory, not falsely claimed from orchestration tests.
- **Rewritten ask:** Remove redundant verification work and change overly broad per-task gating, keeping the complete final safety net and explicit evidence about what ran.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 60

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect the verification command graph, CI/setup consumers, and harness gate semantics; record tooling recall.
2. Add focused regression proof, remove duplicate suite/install work, and keep shared orchestration small with explicit responsibilities.
3. Update review documentation/gating consistently: targeted checks during implementation, document/harness checks for docs-only tasks, fast plus relevant regressions for code review, full on the final revision before merge.
4. Run focused tests and fast verification; report actual timings, limits, and any decisions required. Sol reviews evidence before publication.
5. User-approved follow-up: sanitize all 15 pre-existing scrub findings using safe synthetic placeholders in the path example, signup tests, Git-test identity and repeated sample-edition contact. Preserve normalization, duplicate-account, fixture/contract and Git-identity behavior; run affected checks and verify-docs without weakening scrub.

## Progress
- 2026-10-29: Terra restored nine accidentally removed fixture sentence-final periods. Sol independently reran the strict preservation oracle against current HEAD: identical JSON structure and exactly nine email-only substitutions; `git diff --check` passed. Terra reports 41/41 focused frontend fixture-consumer tests passing (1.63s) and scrub clean. Earlier fast/docs passes predate this punctuation correction; no final-revision full/E2E pass is claimed.
- 2026-10-29: Terra replaced the 15 flagged examples with placeholders without changing scrub policy. Focused signup, identity, scrub, setup and frontend consumer tests passed; `make verify-docs` and final `make verify-fast` passed. See local report for timing and limits.
- 2026-10-29: Sol independently passed all 22 focused tests (6.36s). Read-only triage proved all 15 flagged lines predate this task: six documented/synthetic examples and nine repeated fixture contacts of uncertain provenance. User explicitly approved cleanup of all 15, including synthetic replacement of the fixture contact. Continue the same retained Terra session; no scrub-rule changes authorized.
- 2026-10-29: User approved this verification approach and explicitly requires Sol to plan and Terra to implement. Terra implemented the verification graph and explicit docs-only gate; see the local report for checks and limits.

## Recall
### 2026-10-29T20:12:24+00:00 tooling: RULE-013, RULE-011, RULE-008, INBOX, INBOX
### 2026-10-29T20:25:31+00:00 testing: RULE-012, RULE-007, RULE-005, INBOX, INBOX
### 2026-10-29T20:25:31+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX

## Artifacts
- harness-local/scratch/verification-workflow/terra-implementation-brief.md
- harness-local/scratch/agent-policy-task-gate.log (prior port-collision evidence)
- harness-local/scratch/verification-workflow/terra-report.md
- harness-local/scratch/verification-workflow/final-verify-full.log
- harness-local/scratch/verification-workflow/final-docs-drift.log
- harness-local/scratch/verification-workflow/final-docker-boot.log

## Claims
- Focused orchestration and gate checks passed (22 tests). After cleanup, `make verify-docs` passed in 14.67 seconds and `make verify-fast` passed in 19.69 seconds.
- Final working-tree `make verify-full` passed in 209.14 seconds: 694 fast Python tests passed, 6 existing skips; 322 slow Python tests, 634 Vitest tests and 265 Playwright tests passed. All five CI-excluded browser files ran locally. Sol inspected saved evidence and independently reran the fixture-preservation oracle and diff check successfully.
- `make docs-drift` passed in 1.95 seconds. Docker boot and readiness passed in 35.30 seconds in an isolated Compose project, which was removed afterward; the existing PostgreSQL service remained running. No browser installation was needed. No baseline full-run timing was measured, so no measured speedup is claimed.

## Blockers
- None for the authorized verification-workflow commit. CI-only security/audit jobs were not run locally. Verification included unrelated dirty notebook work; it does not certify subsequent revisions or the selected commit in isolation.

## Terminal Status
- **Current state:** Implementation and requested working-tree verification complete; commit authorized. Task remains IN_PROGRESS pending the separately requested PR/review workflow.
- **Next action:** Commit only TASK-DK0065 changes; preserve unrelated dirty notebook and agent-setup work. No PR or push requested.
- **PR:** none requested
- **Merge commit:** none

## Verification
Focused orchestration/setup/gate tests, make verify-docs, make verify-fast, final make verify-full, make docs-drift and isolated Docker boot/readiness passed. Full-suite evidence includes real browser execution, not only command-count stubs. No --skip-verify used.
