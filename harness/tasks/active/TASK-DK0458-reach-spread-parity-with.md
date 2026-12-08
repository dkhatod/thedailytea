---
id: TASK-DK0458
title: "Reach spread parity with mixed.html"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0455", "TASK-DK0456", "TASK-DK0457"]        # e.g. ["TASK-041"]
created: "2026-11-21"
updated: "2026-11-21"
---

## Goal

The A4 reader shows facing-page spreads, and the live day composes spreads whose hierarchy matches `mixed.html` (cover + contents/weights, News + Watching, Long reads, More + end), judged by the owner side by side.

## Non-goals

No phone redesign (plan steps 7–8). No pixel copy of the hand-placed mockup.

## Definition

- **Assumptions and readings:** Design §15 and ADR amendment 06 describe the spread grammar; `mixed.html` is its reference (round 6–7).
- **Questions asked:** None needed for scope; the owner judges the result.
- **Beyond the ask:** Use the spread as the unit of judgment in the critic, not only the page.
- **Raw material:** `docs/mockups/curated-edition/mixed.html`, `mixed-flatplan.html`, design §15, the critic's spread judge.
- **Method and tools:** Spread-aware pour and reader; critic and judge run on spreads; side-by-side sheets.
- **Independent proof:** Owner review of the live day beside `mixed.html`; the judge passes on all corpus days.
- **Rewritten ask:** Compose and show A4 spreads that match the mixed.html hierarchy, judged side by side.

Spec: `docs/adr/0088-amendment-10-the-edited-paper.md`. Plan and order: `harness-local/agent-workflow/r11-edited-paper-plan.md`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The A4 reader and print.
- **Plausible failure:** Spreads look right in review bundles but the reader pairs pages differently.
- **Falsifier:** Shoot the real reader, not the dev route.

## Plan

1. Spread pairing in the plan and reader.
2. Spread-level critic and judge.
3. Side-by-side review.

## Progress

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
