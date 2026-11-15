---
id: TASK-DK0227
title: "Prove the Broadside grammar end to end"
owner: "Dhruv Khatod"
branch: ""
base: "3814b43858d8527bbbaaa97e1c552ca767ca6f00"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0226"]        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Broadside, end to end, on real material: today's edition composes through the production path to pages whose front earns its role, whose every page ends on an edge or names its spent material, and which carry at least three banker devices across the sequence — drawn by the real reader, measured by the existing gate, scored by the critic, and frozen as the first golden. Done means: one measured record, a critic report with page numbers, a golden that a later change cannot lower silently, and a census comparison with the hand-built sheet.

## Non-goals

No new stance (Broadside's TOML exists), no picture devices (Broadside refuses them), no reader redesign, no curation UI. This task proves one grammar; it does not generalise.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** I read the ask as "show the grammar is real, not only specified". Two readings: (a) a demo page that looks good, (b) a measured record with a judge. I chose (b): the one durable asset here is the witness chain, and a page that fits plus a critic that names its sentences is the only proof that survives a reviewer.
- **Questions asked:** Owner: Broadside first, because text-only means any failure is the grammar's, not the renderer's. The reading floor (15px body, 52–62 characters) is fixed by the north star, so it is not a question.
- **Beyond the ask:** A professional would compare the generated sequence to the hand-built sheet **structurally**, not visually: the same census of roles, devices, columns and statistics, different material. And they would record what the sheet does that the engine still cannot, because that gap is the next task — an honest reach matrix, kept current, like DK0189's.
- **Raw material:** `docs/paper-stance-build.md` §3 (plan the sequence) and §4 (compose with the banker), ADR-0071 §2 (the seven archetypes and what each requires) and §3 (the gesture budget), `docs/paper-north-star.md` (the six beats, which are the actual brief), `backend/app/composition/intent/contract.py` (`Page.role`, `repeats`, `identity`), `backend/app/composition/stance/data/broadside.toml` (allowed and refused archetypes), and the five hand-built sheets at `http://127.0.0.1:8852/directions-scale.html`.
- **Method and tools:** compose the real edition; draw it through the production reader; measure the DOM; run the gate; run the critic; freeze the golden with its score and census; diff the census against the hand-built Broadside sheet and record each difference with a reason.
- **Independent proof:** (1) the measured gate passes on the final revision (a stale record is already refused — proven behaviour); (2) the critic's report names pages, not numbers, and its fault list is compared with the hand-built sheet's; (3) the golden: re-running an unchanged engine reproduces the sequence identically, and a deliberate one-rule change moves exactly the pages that rule touches.
- **Rewritten ask:** "Prove the Broadside grammar on real material: compose it, draw it with the real reader, measure it, score it with the critic, freeze it as the first golden, and publish an honest census comparison against the hand-built sheet including what the engine still cannot do."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Compose today's edition through the production path with the Broadside stance; record the sequence and each page's reason.
2. Draw it in the real reader and measure; run the gate and keep the record.
3. Run the critic; compare its page-by-page report with the hand-built Broadside sheet's census.
4. Freeze the golden (sequence, device census, critic score) and the one-command re-run.
5. Write the census comparison and the reach gap; name the next task from it.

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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
