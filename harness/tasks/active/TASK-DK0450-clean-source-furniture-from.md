---
id: TASK-DK0450
title: "Clean source furniture from facts"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0447", "TASK-DK0448"]        # e.g. ["TASK-041"]
created: "2026-11-21"
updated: "2026-11-21"
---

## Goal

No logo alt text, navigation crumbs, footnote back-references, doubled authors, decks that repeat the lede, or inline code split into paragraphs reach a printed plan on any corpus day, and every source prints a publisher name instead of a feed slug; each removal is a recorded `BodyEdit`.

## Non-goals

No rewriting of source sentences. No change to picture refusal (ADR amendments 07–08).

## Definition

- **Assumptions and readings:** The r10 review found these strings on live p05, p07, p11. The scout found `dedeck()` only runs when the first block is a paragraph, and `_source_name()` falls back to the source id.
- **Questions asked:** None needed — removal of source chrome is an accepted rule (ADR amendment 07); this widens its evidence.
- **Beyond the ask:** Build a corpus chrome-string list from all stored versions, not only the strings we happened to see, and keep each rule falsifiable with a preserve case.
- **Raw material:** Stored item versions for every corpus source; `facts/body.py`, `facts/build.py:140–151`, `plugins/blocks.py:213–255`; the judge's chrome check.
- **Method and tools:** For each pattern: a failing producer test from a real stored body, the smallest rule, and a preserve test where the same words are editorial.
- **Independent proof:** The judge's chrome and duplicate-deck checks pass on all corpus days; an independent reviewer samples 20 cleaned bodies for lost editorial text.
- **Rewritten ask:** Remove source furniture from bodies and names with recorded edits, proven on real stored versions, without losing editorial text.

Spec: `docs/adr/0088-amendment-10-the-edited-paper.md`. Plan and order: `harness-local/agent-workflow/r11-edited-paper-plan.md`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The facts consumer and every printed piece.
- **Plausible failure:** A rule removes real editorial text that resembles chrome.
- **Falsifier:** Each rule has a preserve test; the reviewer sample finds no lost sentence.

## Plan

1. Mine the corpus for chrome candidates and classify them.
2. Fix deck/lede, backrefs, inline code, doubled author, logo alt and crumbs with tests.
3. Source display names from the source's title or feed title.
4. Narrow the beacon rule so `/tr` inside a YouTube video id no longer refuses the still (found by the Stills lane, `evidence/r11-stills/trace.md`). Add a regression for a video id that starts with `tr`, and a preserve test for a real tracking path.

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
