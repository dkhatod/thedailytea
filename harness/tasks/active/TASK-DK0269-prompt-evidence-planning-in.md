---
id: TASK-DK0269
title: "Prompt evidence planning in task templates"
owner: "Dhruv Khatod"
branch: ""
base: "2894c59f51c1b8faed72a638a60c36922885e80a"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "foundation"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Prompt task authors to plan proportional evidence before implementation in both the tracked and fallback task templates, without introducing a mandatory gate.

## Non-goals

Do not change task validation, enforce evidence fields, modify other tasks, or claim prompts prove code quality.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Add a lightweight prompt rather than a new required field or gate; use Claims to record actual results.
- **Questions asked:** Owner approved adding an evidence-planning section to both templates, with no new gate.
- **Beyond the ask:** Verify both real template selection paths and preserve existing validation, so authors see the prompt without breaking older tasks.
- **Raw material:** `harness/tasks/TEMPLATE.md`, `harness/bin/tasks.py` fallback and task creation caller, current Definition tests, evidence-discipline skill.
- **Method and tools:** Add a failing focused test first; exercise tracked and fallback task creation, check ordering and proportional language, then run focused and applicable gates.
- **Independent proof:** Automated tests fail without the prompt and pass for both generated task variants; existing Definition tests still pass without a mandatory evidence section.
- **Rewritten ask:** Prompt non-trivial task authors to identify the consumer, a plausible failure, and an independent falsifier before planning in both template paths; keep the prompt proportionate and ungated, and verify the actual generated artifacts.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect task creation tests and prove both template selection paths.
2. Add a red test, then add the same evidence-planning prompt to both templates.
3. Run focused tests and the appropriate full gate; record evidence and blockers.

## Progress
- 2026-11-11: Added the same optional evidence-plan prompt to tracked and fallback templates after proving both generated-task paths failed without it. Kept Definition validation unchanged.

## Recall
### 2026-11-11T12:39:44+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness/tasks/TEMPLATE.md`, `harness/bin/tasks.py`, `harness/tests/test_task_ids.py`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Generated tasks prompt for proportional evidence before Plan on both template paths | `uv run pytest -q harness/tests/test_task_ids.py -k prompts_proportional_evidence` | Both paths failed before the change; both passed in the focused suite after | Does not show authors use the prompt or improve code quality |
| Existing Definition validation remains compatible | `uv run pytest -q harness/tests/test_task_ids.py harness/tests/test_definition_gate.py` | 20 passed | Does not enforce evidence-plan completion |
| Fast gate | `make verify-fast` | pass: 2077 backend/harness tests and 360 workbench tests passed, 14 skipped total; type, lint, sizes and Svelte checks passed | Excludes slow tests, full browser e2e and production outcomes |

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
- none

## Terminal Status
- **Current state:** Focused tests and fast gate passed; prepare for review.
- **Next action:** Gate to READY_FOR_REVIEW with the recorded fast result; run complete verification before merge.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
