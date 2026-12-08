---
id: TASK-DK0382
title: "Desks: kinds, desks and formats"
owner: "Dhruv Khatod"
branch: ""
base: "aa4867a8c256027743ab186833070a583448caf8"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-16"
updated: "2026-11-16"
---

## Goal

A design note, an edition-with-desks mockup and a Proposed ADR for desks: kinds, desks and formats as three separate axes, so the curated engine can organize an edition into desks (News as a briefing, Local as an agenda, Long reads as features) by data, with a stable order and adaptive room.

## Non-goals

No engine code in this task (the build is a follow-up). No change to plugins beyond naming what kinds they emit.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Owner, 16 Nov: desks derived from source groups and editable; stable order, adaptive room; design now, build before step 6's build.
- **Questions asked:** Model, order and timing (owner answered); contract shape and format list go to the owner through the ADR.
- **Beyond the ask:** Today's edition must become one desk in the feature format so nothing breaks; an empty desk prints one line on the contents page; the agenda format for events proves the abstraction.
- **Raw material:** plan §8.0, design §5-§7 and §12, page kit, contracts/editorial.py, flow/sections.py, the all_events plugin, the real corpus days.
- **Method and tools:** One Sonnet delegate (design judgment), mockups beside the existing ones, an ADR draft.
- **Independent proof:** The owner's review of the mockup; the ADR shows the existing editions expressed as one desk with no loss.
- **Rewritten ask:** Let the paper have sections that feel like a real paper's, defined by data, without losing the magazine.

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
### 2026-11-16T18:57:02+00:00 composition: RULE-006, INBOX
### 2026-11-16T20:49:53+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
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
