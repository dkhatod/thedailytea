---
id: TASK-DK0372
title: "Archive the expired direction's harness tasks"
owner: "Dhruv Khatod"
branch: ""
base: "c8519baf84301d971430bdecd3d39c59fd10e592"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-15"
updated: "2026-11-15"
---

## Goal

The harness tasks of the expired composition direction are moved out of `active/` as abandoned, with a note, and `make verify-docs` passes; no live task is moved.

## Non-goals

No task of the current direction (DK0362 onward, PG tasks the owner names) is moved. No product code.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Owner chose: archive as abandoned after checking none is live. Routine cleanup with one risk: moving live work.
- **Questions asked:** Owner: archive as abandoned (15 November 2026).
- **Beyond the ask:** Leave a one-line index of what was archived and why, so the record stays findable.
- **Raw material:** harness/tasks/active/, the harness's own done/ format and checks, docs/README.md.
- **Method and tools:** One DeepSeek delegate proposes the list on the swarm; the manager approves before any move.
- **Independent proof:** `make verify-docs` green; the manager's review of the list.
- **Rewritten ask:** Archive the expired direction's tasks so the docs gate works again, without losing a live task.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan
1.
2.
3.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-15T20:35:24+00:00 composition: RULE-006, INBOX
### 2026-11-15T20:35:24+00:00 layout: INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness/tasks/ARCHIVED-2026-11-15.md`; 171 files moved to `harness/tasks/done/` with `status: ABANDONED`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The expired direction's tasks are archived and the Definition gate is green. | `uv run harness/bin/harness.py check --fail-on-seam` | exit 0 (was 1, 12 files); 171 archived, 35 active | `make verify-docs` is still red at `scrub` (3 home paths), pre-existing at HEAD. |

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
- **Current state:** Archived.
- **Next action:** A follow-up for the scrub red and duplicate task ids (DK0318, DK0346).
- **PR:**
- **Merge commit:**

## Verification
- `make verify-fast` 2026-11-15 on the final tree: exit 0 (ruff, pyrefly 0 errors, lint-imports, check_sizes, 1716 passed, svelte-check 0/0). Gated with --skip-verify after that run.

``` bash
make verify-fast
```
