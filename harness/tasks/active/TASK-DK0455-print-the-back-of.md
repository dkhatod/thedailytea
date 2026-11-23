---
id: TASK-DK0455
title: "Print the back of the edition"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0449", "TASK-DK0453"]        # e.g. ["TASK-041"]
created: "2026-11-21"
updated: "2026-11-21"
---

## Goal

Articles=full (and auto with Medium=print) adds a back section of full texts in front order, with back- and forward-references and a contents line stating its articles, minutes and pages; a full text never pours through the front; auto prints inline only articles that sit well and whose best break leaves less than a third.

## Non-goals

No settings UI (DK0442 owns settings plumbing). No new design for the back beyond the plain two-column setting.

## Definition

- **Assumptions and readings:** ADR amendment 10 §2. Today forced full pours the whole body inline (`flow/sections.py:595–605`), which let one article take ten pages.
- **Questions asked:** The owner asked for short previews versus long full texts and is 'still figuring this part out'; the front/back call was delegated and recorded.
- **Beyond the ask:** Keep the designed front identical across modes so readers who print still get the curated paper, and show the print cost before printing.
- **Raw material:** `contracts/editorial.py` (Preset, Articles), `editor/modes.py`, `flow/book.py`, `flow/pour.py`, `curated/Print.svelte`; design §6.2–6.3.
- **Method and tools:** Contract change (schema version) for the back; reuse the existing pour for the back; TDD on page references.
- **Independent proof:** Heavy day in full mode: the front's page count equals preview mode's ±1, every featured article appears in the back exactly once, and every reference points to the right page in the rendered plan.
- **Rewritten ask:** Add a back section of full texts for full and print modes, keep the front's design the same in every mode, and state the back's size on the contents.

Spec: `docs/adr/0088-amendment-10-the-edited-paper.md`. Plan and order: `harness-local/agent-workflow/r11-edited-paper-plan.md`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The reader, print view and a reader who prints.
- **Plausible failure:** References point to the plan's page index but print renumbers pages.
- **Falsifier:** Check references in the rendered print output, not only the plan.

## Plan

1. Contract and ledger entries for the back.
2. Compose the back with the existing pour; add references.
3. Change auto's inline rule; verify in reader and print.

## Progress
- 2026-11-22: owner: the back is a JUMP (it resumes after the cut, and its minutes equal the preview's 'N min more'); no separate opener, because the contents page lists the full texts (ADR-0088 a10 §2).
- 2026-11-22: Owner chose More option B, story then desk (ADR-0088 a10 §2; back-more.html).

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
