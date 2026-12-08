---
id: TASK-DK0558
title: "Settings workspace: rooms, hide and order"
owner: "Dhruv Khatod"
branch: ""
base: "5b8c59bb5cc52e367539b5ac30d0aa94b16fee36"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-06"
updated: "2026-12-06"
---

## Goal

A reader sets a section's room (less/usual/more), hides it, and orders it from a settings workspace, and the next edition prints accordingly.

## Non-goals

Per-paper Look, a second arrival time, custom section names; the composition engine's rules.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The engine reads `desk_rooms`, `hidden` and `position` already but nothing stores them. Chose one table over source columns. Visual direction: workspace in the app's own tokens.
- **Questions asked:** Asked which knobs, proof and scope. Owner chose rooms, hide and order; tests only; rooms and hide first with a mock before wiring.
- **Beyond the ask:** A mock in real material and an ADR with a falsifier, before any migration.
- **Raw material:** ADR-0138, `ledger.py` ROOM_WEIGHTS, `desks.py` open_desks, settings-v5.html and settings-v6.html.
- **Method and tools:** Mock review at 100%, ADR acceptance, then a failing plan test first.
- **Independent proof:** A plan test: saving a room changes the composed Edition and the page count; another reader gets 404.
- **Rewritten ask:** Make a section's room and visibility a stored, tested reader choice, shown in a workspace faithful to the app theme.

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
1. Engine: reader hides and orders sections (`open_desks`, `desk_for`, `Edition.desk_hidden/desk_order`), reason `desk.hidden`.
2. Store: migration 0033 `profile_desks`, repository, service, `GET/PUT /v1/profiles/{id}/desks`, compose reads it.
3. Workspace: v6 settings page, one draft, unsaved bar, Generate now.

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
| A reader's hide and order change which sections print and where | `uv run pytest tests/test_reader_desk_choices.py` | 9 pass, failed first | a saved choice through the real compose is shown in the browser only |
| The settings draft writes only changed sections | `npx vitest run src/lib/settingsV5/deskChoices.test.ts` | 6 pass | UI wiring checked by hand in the browser |
| Saving rooms and hide stores exactly those rows | `psql ... select from profile_desks` after a browser save | technology/more, world/hidden | order not exercised in the browser; no DB test (no TEST_DATABASE_URL) |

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
