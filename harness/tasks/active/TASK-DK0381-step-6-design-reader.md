---
id: TASK-DK0381
title: "Step 6 design: reader choices and the four settings cards"
owner: "Dhruv Khatod"
branch: ""
base: "cc50170193856e2595edbc2c05008785e478f775"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-16"
updated: "2026-11-16"
---

## Goal

A reviewed design, as a clickable mockup and a short design note, for step 6: the reader's choices (presets, time, catch up or read, article mode, colour) set in the reader, and the four paper settings cards (sources with suggestion groups, editions, reading, look); the owner approves it before any build.

## Non-goals

No production code. No change to the engine. The phone reader is steps 7-8, not this task.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Plan step 6 and design §6.4 define the scope; the owner wants to design by eye from mockups, as for the A4 page.
- **Questions asked:** Owner, 16 Nov: polish first, then step 6 drafted as a mockup by a Sonnet agent; news suggestions belong in the sources card.
- **Beyond the ask:** Every setting passes AGENTS.md's configurability test (perceivable outcome, good default, one sentence); the mockup shows what a reader ignores and still gets a good paper.
- **Raw material:** design §6.4, plan step 6 and §8.0, the existing settings screens, the curated reader, the mockups folder.
- **Method and tools:** One Sonnet delegate (judgment work), mockup HTML beside the existing ones, screenshots for the owner.
- **Independent proof:** The owner's review of the mockup; each setting's one-sentence explanation written beside it.
- **Rewritten ask:** Design how a reader shapes their paper, simply, and show it before we build it.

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
| <one sentence a reader would recognise> | `<exact command>` or `path/to/artifact.json` -> `<field>` | <the number or the pass count> | <what this does not cover> |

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
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
