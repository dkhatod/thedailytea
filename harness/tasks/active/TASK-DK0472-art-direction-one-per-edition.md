---
id: TASK-DK0472
title: "Art direction: one per-edition record of the four bold moves"
owner: "Dhruv Khatod"
branch: ""
base: "f013c34668fde16788e630c37fc5b7220710c880"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-23"
updated: "2026-11-23"
---

## Goal

<One or two sentences. What does "done" mean? Be precise enough that the
final claim can be verified against it.>

## Non-goals

<What this task deliberately does NOT touch.>

## Definition
- **Assumptions and readings:** ADR-0088 amendment 11 is the accepted direction; phase 1 builds the per-edition record only and changes no page.
- **Questions asked:** The owner approved bold-moves.html, print default off, and rare earned moves; the manager set the day accent to be solved in the palette layer.
- **Beyond the ask:** Each move is earned from facts or refused with a structured reason, so the reader can ask why a day looks bold.
- **Raw material:** ADR-0088 am.11, docs/mockups/curated-edition/bold-moves.html, editor facts (pictures, quotes, sections).
- **Method and tools:** One typed ArtDirection on the plan, built once in editor/direction.py; red-first unit tests per earn rule.
- **Independent proof:** Fixture editions compose byte-identical with the record attached; the luna judge later rates the bold days.
- **Rewritten ask:** Record, once per edition, which of the four bold moves the day earns and why, without changing pages yet.
- **Consumer and outcome:** The flow (phase 2) reads the record to draw the poster cover, day accent, breathing page and quote spread.
- **Plausible failure:** A move earns on most days and stops being special; a threshold divides by zero on a weak day.
- **Falsifier:** Corpus earn rates per move (phase 2 report) must show rare moves; a zero-weight second feature test must pass.

## Plan
1.
2.
3.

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
