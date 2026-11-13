---
id: TASK-DK0361
title: "Use manager-set task budgets"
owner: "Dhruv Khatod"
branch: ""
base: "b9868883d88f80470c7d726f885ebb8950db98c1"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "foundation"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-12"
updated: "2026-11-12"
---

## Goal

Replace fixed task-template budgets with manager-set, task-specific budgets. Preserve verification and seam gates.

## Non-goals

Do not remove verification gates or change other active tasks.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The user wants managers to set budgets rather than inherit fixed limits; this is a routine template change.
- **Questions asked:** The user requested manager-set budgets and removal of the 60-turn limit.
- **Beyond the ask:** Preserve independent verification and seam protections.
- **Raw material:** Task template, its tests, and agent profile configuration.
- **Method and tools:** Change template text and agent profile frontmatter.
- **Independent proof:** Generate a task and inspect its budget; run focused harness tests.
- **Rewritten ask:** Let managers set budgets without fixed inherited caps while retaining verification gates.

## Budget
- The manager sets a proportionate budget for this task.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** A new harness task receives manager-set budget guidance.
- **Plausible failure:** The generator still emits fixed limits or changes verification gates.
- **Falsifier:** Generate and inspect a task; run focused harness tests.

## Plan
1. Inspect the template and profile configuration.
2. Replace fixed budget guidance without changing verification gates.
3. Test the generator and record evidence.

## Progress
- Owner requested removal of the 60-turn caps and manager-set budgets. Removed the profile fields in local and DeepSeek global agent files. The current session may cache old agent definitions; an existing browser scout subsequently aborted at the previous cap. Changed both the normal task template and the code fallback template.

## Recall
### 2026-11-12T23:27:23+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Harness tests pass after the template change | `uv run pytest harness/tests -q` | 112 passed | Does not prove runtime agent configuration has refreshed. |
| Both task templates state manager-set budgets | Python assertion over `harness/tasks/TEMPLATE.md` and `tasks.DEFAULT_TASK_TEMPLATE` | passed | Does not establish a running agent has no other configured limit. |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- `make verify-fast` stops at Ruff on 10 E501 errors in `backend/tests/_goldens.py`. Running Ruff on that file from `HEAD` reproduces the same 10 errors. The budget-template file passes its targeted Ruff check.

## Terminal Status
- **Current state:** Implementation and focused checks complete. The final gate is blocked by 10 existing Ruff E501 errors; runtime configuration refresh remains open.
- **Next action:** Resolve or coordinate the unrelated baseline failure, rerun the gate, and verify profile refresh after a safe reload.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
