---
id: TASK-DK0457
title: "Make the type cover a family"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0451", "TASK-DK0452", "TASK-DK0454"]        # e.g. ["TASK-041"]
created: "2026-11-21"
updated: "2026-11-21"
---

## Goal

A lead without a usable picture gets a designed type cover — one display headline, the source's own standfirst, an 'Inside' plate with the edition's best picture and its page, at most three small picks — and no cover on any corpus day is only a list of equal headlines.

## Non-goals

Pictures do not change importance. No new Look.

## Definition

- **Assumptions and readings:** ADR amendment 10 §6. The owner is open to text-only covers. The scout found type-only is a fallback layout in `flow/furniture/covers.py:176–189`.
- **Questions asked:** The owner asked for my view; the ADR records it.
- **Beyond the ask:** Make the type cover strong on purpose and still give the cover a picture by pointing honestly into the paper.
- **Raw material:** `flow/furniture/covers.py`, `styles/magazine/covers.json`, `docs/mockups/curated-edition/covers.html`.
- **Method and tools:** Add the family and the Inside plate; a judge check for the equal-list cover; review against `covers.html`.
- **Independent proof:** The owner and an independent reviewer compare the live and no-pictures covers with `covers.html`; the judge's cover check passes.
- **Rewritten ask:** Make the type cover a designed family with an Inside plate, and never print a cover that is only a list.

Spec: `docs/adr/0088-amendment-10-the-edited-paper.md`. Plan and order: `harness-local/agent-workflow/r11-edited-paper-plan.md`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The reader's first page.
- **Plausible failure:** The Inside plate points to a page that changes after flow.
- **Falsifier:** Check the page reference in the rendered plan.

## Plan

1. Add the family and its slots.
2. Pick the Inside picture and reference.
3. Shoot covers for all corpus days and review.

## Progress
- 2026-11-22: Owner chose option C plus B's shape line, with A as the fallback (ADR-0088 a10 §6; type-cover.html).

- 2026-11-21: Created from the r11 edited-paper plan after the r10 draft review. Not started.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

- `docs/adr/0088-amendment-10-the-edited-paper.md`
- `harness-local/agent-workflow/r11-edited-paper-plan.md`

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
