---
id: TASK-PG0008
title: "Run full Playwright suite on pull requests"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "176f6ea36c229b5c0c23f0ac93ef70396de26e57"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-28"
updated: "2026-11-18"
---

## Goal

**Abandoned 18 November (owner):** the nightly already runs the CI-eligible
full suite and the smoke subset guards each PR; the full suite on every PR
added ~7 billed minutes per PR for signal the nightly gives anyway. The e2e
speed pass (18 November) measured the local suite at 2:47 and found no lever
the nightly does not already hold.

Trigger the CI-eligible full Playwright suite on pull requests, in addition to nightly and pushes to main. Preserve Chromium/WebKit coverage and the documented CI exclusions.

## Non-goals

Do not change test selection, browser matrix, dependencies, or the smoke workflow.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Keep the smaller smoke job intact for rapid PR signal while full coverage runs separately; document the intentionally excluded geometry suite.
- **Raw material:** `.github/workflows/e2e.yml` trigger and Playwright job; `.github/workflows/verify.yml` smoke trigger and comments; `frontend/playwright.config.ts` CI testIgnore behavior.
- **Method and tools:** Add `pull_request` trigger to the full e2e workflow; update stale workflow descriptions; inspect YAML and run the local CI-filtered suite.
- **Independent proof:** Workflow contains the PR trigger, and local CI-filtered full suite passes with the existing browser coverage.
- **Rewritten ask:** Run the CI-eligible full Playwright suite on every pull request, in addition to existing triggers, while retaining the smoke job.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect full and smoke workflow trigger contracts.
2. Add pull requests to the full Playwright workflow and update descriptions.
3. Validate the workflow and full CI-filtered browser suite.

## Progress
- 2026-10-28: Confirmed full e2e workflow currently runs nightly and on main; verify.yml already runs nine smoke tests on PRs. Adding a separate full-suite PR run preserves the smoke signal and adds full CI-eligible coverage.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `.github/workflows/e2e.yml`
- `.github/workflows/verify.yml`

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
- **Current state:** IN_PROGRESS
- **Next action:** Validate changed workflow and run full CI-filtered Playwright suite.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
