---
id: TASK-DK0239
title: "Compose the paper at the size the reader needs"
owner: "Dhruv Khatod"
branch: ""
base: "e4c30dcc53f28ff0fea05798a9723d3ac24ea507"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A reader who needs larger text gets a paper **composed** at their size, not a page they have to zoom. Done means the
 reader's text size is authoritative over the stance's body size, the reading view honours it today, and the composed sheet
 can be composed at a chosen scale with the scale recorded on the edition — so the archive says *"composed at 1.25×"* and
 the measured gate re-measures at that scale rather than vouching for a plan it no longer matches.

## Non-goals

No reader redesign, no new setting surface beyond what exists (`textSize` is already a saved preference), no change to
 the stance ladder's steps. It does not change the fact that a page is measured: it makes the scale an input to the
 measurement.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner's requirement is accessibility: *some users can be hard of seeing*, so the
  reader's size must win over the stance's design. Two shapes exist: (a) scale the **rendered** sheet — the page reflows
  and the plan's measurement stops being true; (b) make the scale a **composition input** — the page is composed and
  measured at that scale, and the plan stays the witness. I chose (b) for the sheet and (a) for the reading view, because
  the reading view's text is reflowable by nature and the sheet's is not.
- **Questions asked:** the owner asked for the reader's size to be respected and scaled to. The sub-question this task
  answers itself: **what does the archive say?** The edition records `text_scale`, so a paper composed for a low-vision
  reader is honest about it — an archived edition keeps its voice *and* its size.
- **Beyond the ask:** a professional would let the ladder be the interface: `textSize` already snaps to `onLadder`, so the
  stance's ten steps are the rungs. That means a reader's choice is expressible as a stance-shaped input (a rung), not a
  free number, and every rung is a scale the stance already believes in. Use the ladder; do not introduce a second notion
  of size.
- **Raw material:** `frontend/src/lib/reader/settings.ts` (`textSize`, `MIN/MAX_TEXT_SIZE`, `onLadder`),
  `ArticleReader.svelte` (`--article-size`), `Reader.svelte`, `stance/typography.py` (the ten steps and `Measure`),
  `intent/geometry.py` (the box), `intent/contract.py` (`build_intent(shape=...)`), and the plan's `geometry` record.
- **Independent proof:** four checks: (1) the reading view uses the reader's size over the stance's body size — a test at
  the rendered surface, not a comment; (2) a sheet composed at rung *n* has a plan whose rows differ from rung 1 and whose
  measured gate passes at that rung; (3) the edition records the rung, and a reload of the archive composes/prints at it;
  (4) a reader at the default rung gets byte-identical plans to today, so the change is invisible to most readers.
- **Rewritten ask:** "Respect the reader's text size: the reading view obeys it, the sheet is composed at the reader's
  rung of the stance ladder and measured there, and the edition records the rung so the archive is honest."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Write down the precedence rule (reader > stance for the reading view; reader's rung is a composition input for the
   sheet) and the archive consequence (`edition.text_scale`).
2. Reading view: assert the rendered surface uses `textSize` over the stance's body step. Red-before by removing the
   override.
3. Sheet: thread the rung into `build_intent` as a scale input; derive the geometry and the type steps from it; the plan
   records both the rung and the resulting rows.
4. Re-measure: one page composed at rung 1 and at rung n, both through the gate, with different row counts and both
   fitting.
5. Default rung: byte-identical plan to today, asserted.


## Progress
- 2026-11-11: opened at the owner's accessibility requirement. Today `textSize` reaches only the article view; the sheet
   offers zoom, which is not the same thing for a reader who needs larger text on a measured page.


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
