---
id: TASK-PG0030
title: "Correct shared night masthead assertion"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "72a8e1e45897d890d68d770342962ac745f3cec7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-10"
updated: "2026-11-10"
---

## Goal

Confirm and correct the shared-night brand color assertion, then run isolated targeted tests.

## Non-goals

Product code and other tests.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The requirement applies to the brand, not the separately styled weather control. This is a routine assertion correction.
- **Questions asked:** None needed — one reasonable approach; no product behavior changes.
- **Beyond the ask:** Preserve trustworthy regression coverage without changing unrelated expectations.
- **Raw material:** User requirement, masthead CSS, mockup, and existing Playwright test.
- **Method and tools:** Inspect CSS inheritance and run a single Playwright file with isolated servers.
- **Independent proof:** Browser computed-color assertions on all four routes.
- **Rewritten ask:** Verify the requirement against the actual masthead; update only the stale brand assertion and run isolated targeted browser tests.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Verify the requested color against the source and existing test.
2. Change only the brand assertion.
3. Run the targeted test with isolated servers.

## Progress
- 2026-11-10: Confirmed the brand inherits #f4e8cf; updated only its assertion. The weather control uses a separate color.

## Recall
### 2026-11-10T04:39:37+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- frontend/src/routes/home/shared-night.e2e.ts

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npx playwright test src/routes/home/shared-night.e2e.ts --config playwright.isolated-temporary.config.ts --workers=1 --reporter=line
  result: 4 passed; temporary configuration used fresh servers on ports 43173 and 43180 and was removed afterwards.
- kind: criterion_met
  criterion: Correct the shared-night brand color assertion.
  evidence: Mastbar.svelte sets #f4e8cf and the browser test passed on four routes.

## Blockers
- Full review gate not run: the request restricts verification to isolated targeted tests; the worktree contains unrelated concurrent changes.

## Terminal Status
- **Current state:** Targeted test passed; not gated for review.
- **Next action:** Run the full review gate on the integrated revision when appropriate.
- **PR:**
- **Merge commit:**

## Verification

``` bash
npx playwright test src/routes/home/shared-night.e2e.ts --config playwright.isolated-temporary.config.ts --workers=1 --reporter=line
```
