---
id: TASK-DK0451
title: "State item form"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0448"]        # e.g. ["TASK-041"]
created: "2026-11-21"
updated: "2026-11-21"
---

## Goal

Each item's facts state a `form` (article, commerce, transcript, code, notice, event, video, audio) with recorded evidence; commerce never leads or prints in full in the front, transcripts go to Listening or print as a preview with listening length, code prints as a preview, and ambiguous items stay articles.

## Non-goals

No model-based classification. No change to scoring weights beyond the form gates.

## Definition

- **Assumptions and readings:** ADR amendment 10 §5. The REI deals list led the heavy day; two Decoder transcripts printed as reading features.
- **Questions asked:** None needed — decided in the ADR under the owner's delegation; the owner's preservation rule decides ambiguous cases.
- **Beyond the ask:** Measure the classifier against a hand-labelled set of corpus items with precision per form, so a later model swap has a baseline.
- **Raw material:** All stored items of the corpus days; `facts/build.py`, `editor/order.py:280–306` (`choose_lead`), `editor/modes.py`.
- **Method and tools:** Hand-label about 150 corpus items; heuristic features with evidence fields; tests per form plus a preserve set.
- **Independent proof:** 0 of 147 judged articles demoted (the false-demotion rate is below about 2% at 95%); commerce and transcript recall with Wilson intervals, at least the strawman's; the judge's lead-fitness check passes on the heavy day.
- **Rewritten ask:** State each item's form from evidence, gate leads and full printing by form, and prove the classifier on a labelled corpus set.

Spec: `docs/adr/0088-amendment-10-the-edited-paper.md`. Plan and order: `harness-local/agent-workflow/r11-edited-paper-plan.md`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The editor's lead, desk and mode choices.
- **Plausible failure:** A legitimate article with a price in it becomes commerce and loses its place.
- **Falsifier:** The labelled set includes articles that mention prices, interviews that are not transcripts, and posts with a little code.

## Plan

1. Label the set and record it as a fixture.
2. Add `form` and its evidence to facts (schema version).
3. Gate lead, mode and desk routing by form; flip the judge's lead check.

## Progress

- 2026-11-21: Created from the r11 edited-paper plan after the r10 draft review. Not started.
- 2026-11-21: Ground truth ready (`harness-local/corpus/labels/`, private): 322 unique items (82 fixed by source kind, 168 judged and not source-fixed). An independent blind second annotator agreed on 33 of 34 (multiclass kappa 0.79); 4 guideline gaps have proposed rules (`evidence/r11-labels/forms-agreement.md`). Keyword strawman on the 168: commerce P 0.00 / R 0.00 (support 4), transcript P 0.20 / R 0.11 (support 9), notice R 0.00 (support 4), article P 0.88 / R 0.93 (support 147).
- 2026-11-21 (manager): **The acceptance bar is reframed.** With 4 commerce and 9 transcript items, a per-form precision of 0.95 cannot be measured. The costly error is demoting a real article: it loses the lead or its full text. Bar:
  1. **0 of 147 judged articles get a non-article form.** By the rule of three this bounds the false-demotion rate below about 2% at 95%.
  2. Recall on commerce and transcript is reported with Wilson intervals, and must at least match the strawman.
  3. All 10 hard ids are listed with the classifier's answer.
  4. Before the classifier is tuned, the four guideline gaps become written rules.
  More labelled commerce and transcript items from new corpus days would tighten recall; that is not required for this task.

## Recall
### 2026-11-21T16:48:37+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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
