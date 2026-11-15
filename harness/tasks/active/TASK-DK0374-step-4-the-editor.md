---
id: TASK-DK0374
title: "Step 4: the editor pass, selection and order with reasons"
owner: "Dhruv Khatod"
branch: ""
base: "05df607a89f2d85bff34eb199f19ed8ea7637c39"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-15"
updated: "2026-11-15"
---

## Goal

`app.curated.editor` turns facts plus inputs (preset, favourites, history) into a valid editorial plan: points selector with structured reasons, lead, reading order by tempo, pairings, rundown groups, the time budget, carry-over; every corpus item placed once; scored against the owner's answer key when it exists.

## Non-goals

No layout. No learned model. No storage of outcomes (step 10).

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Facts exist (DK0371). Design §7.2 and plan §8.0 give the signals, the budget, the default preset (Weekend) and carry-over (7 days).
- **Questions asked:** Owner: answer key as a tick list; Weekend default; sittings 5/20/60; watch and listen time not counted; excerpts never featured as articles.
- **Beyond the ask:** Reasons that name the control which would change them (design §6.1); a selector whose every number lives in one place so a later model can replace it behind the same output.
- **Raw material:** Design §2, §5-§7; plan §8.0; the facts contract and builder; the corpus; the answer key when saved.
- **Method and tools:** One warm DeepSeek delegate (the facts agent), TDD, swarm kickoff with questions first.
- **Independent proof:** Every item placed once and every feature has a reason (property tests over corpus and fixtures); agreement with the owner's answer key.
- **Rewritten ask:** Build the editor that a reader would call curated, and that an outside judge can score.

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
- 2026-11-15: First pass (agent 10db80e3): `app.curated.editor` (9 modules, all under 170 lines), series-prefix trim; 155 tests; `make verify-fast` green (delegate). Kickoff forks went unanswered (manager's watcher bug, fixed); the delegate took reversible options, all single constants. Manager rerun: 147 passed, 1 skipped (answer key absent); lint-imports 12 kept.
- Open: heavy day spends 5 of 60 reading minutes because 0-minute notices fill the 10 feature slots; whether a notice may lead; the answer key.

## Recall
### 2026-11-15T21:07:08+00:00 composition: RULE-006, INBOX
### 2026-11-15T21:07:08+00:00 layout: INBOX, INBOX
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
- Step 4 follow-up: align the editor's pairing rule with flow.js's pairingFor (same creator and kind, else same creator, plus 'more' rows), as the fixture converter now encodes (DK0373 round 3).
