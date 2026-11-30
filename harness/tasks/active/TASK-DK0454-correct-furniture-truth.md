---
id: TASK-DK0454
title: "Correct furniture truth"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0449"]        # e.g. ["TASK-041"]
created: "2026-11-21"
updated: "2026-11-21"
---

## Goal

The folio prints the section's name and the preset prints only on the cover; the contents number only printed desks; counts agree in number; headline-to-byline and end-of-article spacing follow the page-kit scale; small gold furniture meets WCAG AA contrast on both stocks; the phone folio does not wrap.

## Non-goals

No new layouts, no cover changes (DK0457).

## Definition

- **Assumptions and readings:** ADR amendment 10 §8 and the r10 review. The scout found the 1/3/5 bug at `flow/furniture/desk_contents.py:105–117` and the folio label at `flow/furniture/head.py:140–156`.
- **Questions asked:** None needed — each item is a defect against the page kit; this is routine correctness work.
- **Beyond the ask:** Add each fault as a judge check so it cannot return; measure contrast from the style tokens instead of eyeballing.
- **Raw material:** `flow/furniture/*`, `styles/magazine/*.json`, the r10 shots, WCAG 2.2 contrast formula.
- **Method and tools:** One failing check per fault; smallest fix; a contrast test over the style's colour roles.
- **Independent proof:** The judge's furniture checks pass on all corpus days and frames; the contrast test passes for every Look.
- **Rewritten ask:** Fix the folio, numbering, plurals, spacing, contrast and phone folio, each guarded by a judge check.

Spec: `docs/adr/0088-amendment-10-the-edited-paper.md`. Plan and order: `harness-local/agent-workflow/r11-edited-paper-plan.md`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** Every printed page in A4, phone and print.
- **Plausible failure:** A fix holds in A4 and breaks in the phone frame.
- **Falsifier:** Checks run over both frames and every Look.

## Plan

1. Write the checks.
2. Fix each fault.
3. Shoot both frames and compare with r10.

## Progress
- 2026-11-22 (OakNova, from the r11 baseline): add these. The end block shares the last story's page, and the page prints two folios ('16' and '- 30 -'): `r11-baseline/paper-heavy-2026-11-14-desks-a4-p16.png`. Also 'COVER · QUIET' and 'COVER · RUNDOWN' internal words in the footer.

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
