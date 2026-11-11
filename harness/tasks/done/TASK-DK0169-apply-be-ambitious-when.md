---
id: TASK-DK0169
title: "Apply be ambitious when creating tasks"
owner: "Dhruv Khatod"
branch: ""
base: "0c3ea9af7f69a51b6c846eb7f7df79c895371990"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-07"
updated: "2026-11-11"
---

## Goal

Require agents to read and apply the be-ambitious skill when framing every harness task, with a lightweight pass for routine work.

## Non-goals

Do not add model calls, new gates, or task template fields.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve owner approval and avoid enlarging routine tasks.
- **Raw material:** AGENTS.md, the task template, and the be-ambitious skill.
- **Method and tools:** Add a concise instruction to the existing workflow.
- **Independent proof:** Run the docs-only harness gate.
- **Rewritten ask:** Require a proportional be-ambitious pass before writing each task definition, without extra ceremony.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Update the task creation instruction.
2. Verify the docs-only change and record evidence.

## Progress
- 2026-11-07: Owner approved applying the skill to every task, with a lightweight pass for routine work.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- AGENTS.md: task creation workflow.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: criterion_met
  criterion: Apply the skill when framing every task, with a lightweight pass for routine work.
  evidence: AGENTS.md workflow step 1.

## Blockers
- none

## Terminal Status
- **Current state:** Ready for docs-only verification.
- **Next action:** Run the docs-only review gate.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
uv run harness/bin/harness.py task update TASK-DK0169 --status READY_FOR_REVIEW --docs-only
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
