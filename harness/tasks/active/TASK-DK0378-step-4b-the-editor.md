---
id: TASK-DK0378
title: "Step 4b: the editor and facts on real material"
owner: "Dhruv Khatod"
branch: ""
base: "ff8f0e06dddf3e49357e5e7b31a1286d964dfda0"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-16"
updated: "2026-11-16"
---

## Goal

On the real days, the editor chooses a lead worth the cover and features what the sitting earns (no 1-minute full features), and the facts carry clean text (entities decoded, feed chrome removed, series and show suffixes trimmed by the owner's rule); judged on the station by the owner's verdicts.

## Non-goals

No layout change (step 2 lanes). No new signals beyond design §7.2. No model.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The manager's review of the real heavy day (evidence/manager-review-real-heavy.md): a 1-minute lead, 14 features, raw entities, feed chrome. The editor was built on the fixture, where every item is substantial.
- **Questions asked:** Owner: judge the selector by his verdicts and by opens, not an answer key; Weekend default; excerpts never full.
- **Beyond the ask:** Make the lead and feature rules explainable reasons the reader can see ('Set by: your sitting'), not hidden thresholds; every new number named and provisional.
- **Raw material:** Design §2, §6.2, §7.2; plan §8.0; the real corpus; the station; the editor and facts code.
- **Method and tools:** One DeepSeek delegate, TDD on corpus properties, the station for viewing.
- **Independent proof:** Property tests on all corpus days (lead length floor, no 1-minute full feature, no raw entity, no chrome paragraph); the owner's verdicts on the station.
- **Rewritten ask:** Make the editor and the facts behave like an editor on real material.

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
### 2026-11-16T03:14:25+00:00 composition: RULE-006, INBOX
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
