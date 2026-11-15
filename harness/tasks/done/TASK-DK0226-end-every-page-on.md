---
id: TASK-DK0226
title: "End every page on an edge with the banker"
owner: "Dhruv Khatod"
branch: ""
base: "3814b43858d8527bbbaaa97e1c552ca767ca6f00"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0225"]        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

The banker: before a page is allowed to end in air, the composer spends what it has to end cleanly — a pull quote whose removal levels the columns, a statistic the story states, a margin note, a subhead with clearance, a wider measure that removes rows, a shorter page at a section end, or air *with a reason*. Done means: every page records `banked` with the chosen device, the rows free before and after, and the devices it rejected and why; no page ends in silence; and no banker ever invents content.

## Non-goals

No archetype selection, no stance resolution, no reader change, no new look, no manual placement. It does not decide what the page is for — it decides how it ends.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The banker could be (a) a fill-maximiser, (b) a craft decision with a cost and a reason. I chose (b): `docs/paper-stance-build.md` records that air is both the enemy and the material, and that the fix is not filler. ADR-0071 §5 fixes the catalogue and each device's cost, so the work is the solver, the recording, and the guard against mosaics.
- **Questions asked:** Owner answered: Broadside first, so picture devices are refused there — the useful test that the device list is driven by the stance. The catalogue's order is not asked: ADR-0071 already fixes it.
- **Beyond the ask:** A professional would make the banker's failure visible rather than clever: when no device fits, record every candidate, its estimated rows and why it was rejected, so a human can read why a page is short. And they would set the anti-mosaic guard first — one banker per page — because a solver that can always add something will always add something.
- **Raw material:** `docs/paper-stance-build.md` §3 (plan the sequence) and §4 (compose with the banker), ADR-0071 §2 (the seven archetypes and what each requires) and §3 (the gesture budget), `docs/paper-north-star.md` (the six beats, which are the actual brief), `backend/app/composition/intent/contract.py` (`Page.role`, `repeats`, `identity`), `backend/app/composition/stance/data/broadside.toml` (allowed and refused archetypes), and the five hand-built sheets at `http://127.0.0.1:8852/directions-scale.html`.
- **Method and tools:** estimate rows with the committed metric tables (no browser); choose by (fit into capacity ± 2 rows, editorial value) and record every candidate. A pull quote costs its own rows and absorbs the sentence's rows from the body — the only banker that both adds and removes text. Verify each choice through the paginator, then through the measured gate.
- **Independent proof:** (1) the measured gate on real pages: a banked page still fits, and a page that ends short names its rows; (2) the critic: `hollow` and `banal` fall on a corpus where they now occur and `crowded` does not rise; (3) an adversarial corpus where nothing fits — every page must record a rejection list rather than print air silently.
- **Rewritten ask:** "Give the composer a banker: a small deterministic catalogue of devices it can spend to end a page on an edge — chosen by what the material states, recorded with the rows it saved and the candidates it rejected — and prove with the critic that it helps pages without turning them into mosaics."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read the paginator's page-end code and `intent/plan.py`'s existing stat and pull-quote regions; list what each device already costs today, in rows.
2. `backend/app/composition/intent/banker.py`: candidates, eligibility (the stance's device flags and what the item states), cost in rows, the levelling rule for a pull quote, and the record.
3. One banker per page, enforced; a refusal list recorded when nothing fits; `short-for-material` only at a section end, with the rows named.
4. Rules tests per device (legal, illegal, cost), the anti-mosaic test, and one measured page per device.
5. Run the critic before and after on the real corpus and record the delta.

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
