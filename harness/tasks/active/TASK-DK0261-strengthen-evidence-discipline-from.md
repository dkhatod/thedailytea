---
id: TASK-DK0261
title: "Strengthen evidence discipline from composition reviews"
owner: "Dhruv Khatod"
branch: ""
base: "c39abd81d57a8b6df63d5af3337a085cffc3a1bc"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "foundation"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Review recurring composition-review failures and improve the evidence-discipline skill where those failures expose a gap. Report what was checked and what remains unproved.

## Non-goals

Do not modify composition code or other agents' in-flight work. Do not claim that changing a skill proves future compliance.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner asks for an evidence-based retrospective and permits a targeted skill edit, not a composition change.
- **Questions asked:** None needed — one reasonable approach is to capture recurring, reproduced gaps without changing product behavior.
- **Beyond the ask:** Turn specific review catches into a short method for finding the next unseen failure, including experience quality as distinct from correctness.
- **Raw material:** The prior review reproductions, their source files, the existing skill, and the harness skill format.
- **Method and tools:** Trace observed defects to the skill, make targeted edits, inspect the diff, and run applicable docs verification without disturbing concurrent work.
- **Independent proof:** Review each new instruction against a concrete prior reproduction and validate skill frontmatter; automated checks cannot prove future agent behavior.
- **Rewritten ask:** Analyze the agent and reviewer failure patterns, improve the skill only where evidence warrants, and report evidence, limits, and remaining risks.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Compare the skill against reproduced failure patterns.
2. Make only the missing, reusable changes and remove misleading absolutes.
3. Validate the skill and document verification limits.

## Progress
- Reviewed the prior composition and gate reproductions. Updated the evidence-discipline skill with consumer handoffs, neighbouring counterexamples, gate controls, revision-bound reporting, and a separate experience check. Replaced an unconditional fill target and added an order-and-continuity failure class.
- Generalized the instructions and examples for other projects while keeping existing failure-class numbers stable.

## Recall
### 2026-11-11T11:54:43+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `.agents/skills/evidence-discipline/SKILL.md`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The skill includes transferable handoff, gate and continuity checks without a universal fill rule or a project-specific tracker dependency. | `git diff --check -- .agents/skills/evidence-discipline/SKILL.md harness/tasks/active/TASK-DK0261-strengthen-evidence-discipline-from.md` and a Python frontmatter/content check | passed | Does not prove agents follow the instructions or that the checks catch every defect. |
| Documentation gate | `make verify-docs` | blocked at harness check: TASK-DK0225 has an unfilled Independent proof field | Remaining gate steps did not run; the task belongs to another agent. |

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
- `make verify-docs` is blocked by TASK-DK0225, which another agent owns. The owner said not to work on that blocker.

## Terminal Status
- **Current state:** Skill edited; scoped checks passed. Full docs gate is blocked by concurrent task metadata.
- **Next action:** The other task owner resolves its own metadata; rerun the docs gate on the final revision when appropriate.
- **PR:** Not requested.
- **Merge commit:** Not merged.

## Verification

``` bash
make verify-fast
```
