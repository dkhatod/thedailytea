---
id: TASK-DK0233
title: "Split the five over-budget main files"
owner: "Dhruv Khatod"
branch: ""
base: "94401ab8c0972c7ea98cd125049bb878f7bf481f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "tooling"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

<One or two sentences. What does "done" mean? Be precise enough that the
final claim can be verified against it.>

## Non-goals

<What this task deliberately does NOT touch.>

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** <what you assumed, and the interpretations you
  saw; say why you chose this one>
- **Questions asked:** <the questions you put to the owner and the answers you
  got; write "none needed — one reasonable approach" when the ask was specific>
- **Beyond the ask:** <what a top professional in this field would do here that
  the requester is not asking for>
- **Raw material:** <the rawest sources to work from — spec sections, invariants,
  a failing repro, real data — not a digest or summary of them>
- **Method and tools:** <the specific methods and tools to use>
- **Independent proof:** <what, other than the agent or the requester, would
  show the result is right>
- **Rewritten ask:** <the request restated to ask for exactly the above>

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1.
2.
3.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-12-02T03:09:53+00:00 ci: RULE-004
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
| Seven backend files fit their budgets | `python3 scripts/check_sizes.py` on lane/spotify-size-cleanup | 8 problems before, only SourceManager 1239/1232 after (exit 1) | SourceManager belongs to the frontend lane; no green local run yet |
| No test was lost or weakened | per-file collection before and after; `uv run pytest <affected files> -q` | 170 collected and 137 passed both times; 33 DB skips | Postgres-backed tests were not executed here |
| Boundaries still hold | `uv run lint-imports`; `uv run ruff check` on 14 files | 5 contracts kept; ruff clean | pyrefly was not run in this lane |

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
- **Current state:** seven backend breaches split into narrow modules; uncommitted.
- **Next action:** combine with the scrub lane, cherry-pick the frontend copy extraction, merge into the stack.
- **PR:** cleanup branch, none yet
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
