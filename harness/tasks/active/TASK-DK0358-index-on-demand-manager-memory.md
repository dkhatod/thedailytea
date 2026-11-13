---
id: TASK-DK0358
title: "Index on-demand manager memory"
owner: "Dhruv Khatod"
branch: ""
base: "b9868883d88f80470c7d726f885ebb8950db98c1"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-12"
updated: "2026-11-12"
---

## Goal

Create a short on-demand index for future manager sessions. Link the active handoff and existing authoritative sources without copying their full content.

## Non-goals

Do not change product behavior, rewrite historical evidence, or add an automatic context loader.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner wants local files loaded only when relevant. Keep existing product docs and task evidence authoritative.
- **Questions asked:** None needed — the owner specified local, on-demand memory and handoff links.
- **Beyond the ask:** Prevent stale instructions from outranking current owner decisions, ADRs, or live task status.
- **Raw material:** Root and local instructions, current handoff, backlog, north star, ADRs, and active task files.
- **Method and tools:** Add a compact index with purpose and loading rules. Add a restart pointer and current checkpoint to the existing handoff.
- **Independent proof:** Check that each local target exists and that the handoff points to the index. Inspect the index for automatic loading claims.
- **Rewritten ask:** Give future sessions a small restart map and optional topic links, while keeping detailed history in its existing files.
- This is routine documentation organization; it changes no product behavior.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** A future manager session finds current work and selectively reads relevant details.
- **Plausible failure:** Links point at missing files, stale instructions masquerade as current, or all detail is copied into the restart map.
- **Falsifier:** Verify linked paths exist and inspect the current checkpoint against the owner’s latest decisions. Historic sources must remain available but clearly labelled.

## Plan
1. Inspect the current personal workflow, handoff, and existing sources.
2. Create a concise on-demand index and add a current handoff pointer.
3. Check paths and run the applicable documentation gate.

## Progress
- The owner requested on-demand local memory and a handoff that links to detailed context instead of loading all of it.
- Added a topic index, a current handoff checkpoint, and pointers from personal instructions and workflow README. Twenty target paths and both restart pointers exist. The docs-only gate failed on eight other task definitions; no gate pass is claimed.

## Recall
### 2026-11-12T21:37:47+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/agent-workflow/session-memory.md` and `harness-local/agent-workflow/handoffs/2026-11-11-composer-manager-next.md`.
- `harness-local/AGENTS.md` and `harness-local/agent-workflow/README.md` link to the index.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The restart map references existing source files. | Python `Path.exists()` on 20 explicitly listed source paths and string checks on handoff and local instructions | 20 exist; both pointers present | Does not prove future sources remain current or all advice is correct. |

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
- The docs-only gate failed on eight other existing harness tasks with missing or unfilled Definition fields. `TASK-DK0358` was not named among the errors. Do not edit other contributors' tasks without coordination. Capture `a930a0a0-3f23-43b6-bd7b-b1930c92e364`.

## Terminal Status
- **Current state:** Index and handoff checkpoint written; docs-only gate failed on eight other task definitions.
- **Next action:** Coordinate resolution of the unrelated task definitions, then rerun the docs-only gate.
- **PR:** Not requested.
- **Merge commit:** Not applicable.

## Verification

``` bash
uv run harness/bin/harness.py task update TASK-DK0358 --status READY_FOR_REVIEW --docs-only
```
