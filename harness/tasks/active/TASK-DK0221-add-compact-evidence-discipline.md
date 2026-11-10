---
id: TASK-DK0221
title: "Add compact evidence discipline skill"
owner: "Dhruv Khatod"
branch: ""
base: "1d4afa43efd9aefd82d8a8289859719bf0b860ee"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-10"
updated: "2026-11-10"
---

## Goal

Add a compact project skill that scopes observable behavior and falsifying evidence before TDD implementation.

## Non-goals

Do not change production code, other skills, or personal agent configuration.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner wants a compact implementer skill for scoping behavior before TDD, not a reviewer skill or a new project-wide gate.
- **Questions asked:** Project-only or personal scope? The owner chose project-only.
- **Beyond the ask:** Preserve the specific failure pattern without duplicating test and debugging skills.
- **Raw material:** The reviewed source-to-output, evidence-boundary, and adversarial-case failures.
- **Method and tools:** Write one concise skill and check its frontmatter and trigger language.
- **Independent proof:** Parse the frontmatter and run the documentation gate.
- **Rewritten ask:** Add a project-local skill that prompts the implementer to define observable output, an independent oracle, and a falsifying test before implementation. This is routine documentation.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Write the compact skill.
2. Check its frontmatter and documentation gate.
3. Record the evidence and gate the task.

## Progress
- 2026-11-10: The owner chose project-only scope, requested compact guidance, and clarified that the skill must guide implementers before TDD.

## Recall
### 2026-11-10T04:29:07+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `.agents/skills/evidence-discipline/SKILL.md`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: file_exists
  path: .agents/skills/evidence-discipline/SKILL.md
- kind: criterion_met
  criterion: Compact skill scopes observable output, an independent oracle, and a falsifying test before implementation.
  evidence: Skill is 14 lines; structural frontmatter check passed.
- kind: command_ran
  command: make verify-docs
  result: blocked by unrelated existing scrub findings

## Blockers
- `make verify-docs` fails at scrub on `docs/handoffs/brief-template.md` and `docs/studies/shots/current-composer-a4.png`. These files are outside this task.

## Terminal Status
- **Current state:** IN_PROGRESS; documentation gate blocked.
- **Next action:** Resolve the unrelated scrub findings, then rerun the docs-only gate.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-docs
```
