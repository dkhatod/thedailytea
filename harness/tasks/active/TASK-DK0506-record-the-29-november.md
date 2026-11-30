---
id: TASK-DK0506
title: "Record the 29 November engine direction in the design"
owner: "Dhruv Khatod"
branch: "lane/docs-direction"
base: "7894e1777a19bf5a69cd806c85f74668e3e69d12"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

The design's §13 states the owner's 29 November engine direction, so every contributor works to the same scope.

## Non-goals

No code, ADR or style change. No private planning paths in the product docs.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner asked that docs be up to date to stop scope drift; I read this as recording decided direction in the product voice, in design §13 where build decisions live.
- **Questions asked:** The owner answered length, phone, cover, alcove, merge, More, proof and shape-change questions on 29 November; each bullet records one answer.
- **Beyond the ask:** Name the first extensibility target (ADR-0100 remainder) and the accessibility rule for layered type, so lanes inherit them.
- **Raw material:** The owner's verbatim answers of 29 November, design §13, implementation plan §2.9, ADR-0100.
- **Method and tools:** One additive section; `make verify-docs`.
- **Independent proof:** The owner reads the section; `make verify-docs` passes.
- **Rewritten ask:** Add a dated owner section to design §13 that states the current engine direction, and nothing else.
Routine: docs-only, additive, one file.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- Docs-only: evidence is the owner's read and `make verify-docs`.

## Plan
1. Add the section to design §13.
2. Run `make verify-docs`.
3. Commit; merge into lane/integration.

## Progress
- 2026-11-30: Added §13 'The engine direction (29 November 2026)'. `make verify-docs`: seam gate passed; scrub rc=2 with 41 findings, identical on the base without this change (pre-existing home paths in task files and harness-local logs); 0 findings in this task's files.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- docs/curated-edition-design.md §13

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Design §13 records the owner's 29 Nov direction | `git diff 7894e177 -- docs/curated-edition-design.md` | +32 lines, one section | Owner has not yet re-read the wording |
| The change adds no scrub finding | `make verify-docs` here and on the base | 41 findings both; 0 in changed files | Pre-existing scrub findings are not fixed |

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
- **Current state:** committed on lane/docs-direction, merged into lane/integration
- **Next action:** owner reads §13; PR at the finish line
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
