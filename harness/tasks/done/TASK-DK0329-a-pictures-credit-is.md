---
id: TASK-DK0329
title: "a picture's credit is not closing furniture"
owner: "Dhruv Khatod"
branch: ""
base: "cc937979b8e52630c0ad36c01f150cc463a28774"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A picture's credit prints with its picture. Today the paper excludes it as the platform's prompt, so the reader gets the
image and not the attribution.

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** `item-26` block 8 is the paragraph **"In her natural habitat | Getty"**, and it sits in the source right under the
wire photograph it credits. The plan excludes it under `excluded.closing-furniture {why: "the platform's prompt, by its own
text: not the item's text"}` — so **no plan of the eight draws a picture credit at all** (0 in every shape, and 0 before the
promo-run change too, so this predates it).

**Assumptions.** (1) **The destructive decision rests on one fact.** A caption's shape ("a short line with `" | "`") is being
read as a platform prompt, and one fact is never enough to delete (`evidence-discipline`; ADR-0079). (2) **The second fact
exonerates it**: the block follows a picture, and its trailing part names an agency or a person — the credit's target.
(3) A platform prompt ("Leave a comment", "Share this") has *neither* of those: it follows no picture and names nobody.

**Rewritten ask.** `trailer.py`'s closing-furniture rule asks **two** facts, not one: the platform's own text **and** no
picture above it. A caption-shaped block bound to the picture above is **not closing furniture** — it prints, or, where its
picture is on another page, it records `credit.separated`. A real prompt inside a closing run is still excluded, with the same
reason it has today.

**Ambition.** Goal beyond the goal: the paper stops taking credit for photographs it does not credit, and the rule that stops
it is the same two-fact rule that governs the opener, the promo run and the label.

**Falsifiers.**

1. **`long-read` A4 and phone print the credit with its picture** — the block's text appears on the same page as the picture
   it credits, or with `credit.separated {page, picture_page}` when the break separates them.
2. **A genuine platform prompt is still excluded**: a fixture whose closing run holds "Leave a comment" with no picture above
   it carries `excluded.closing-furniture`, and its `why` still names the platform's text.
3. **A caption-shaped line with no picture above it does not become a credit**: no picture, no exoneration.
4. **Mutation**: delete the picture term and falsifier 1 goes red; delete the platform-text term and falsifier 2 goes red.
   Both directions, or the rule either credits every `" | "` line or deletes every credit.
5. The ledger's counts close, and the exclusion list loses exactly the credits it used to hold.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan

1. Read `trailer.py`'s closing-furniture rule and `subheads.credit_of` before changing either; use one predicate, not two.
2. Ask the second fact: is there a picture above, and does the trailing part name someone?
3. The five falsifiers; re-run the affiliate suites; report the before/after counts per shape.
4. Do not touch `contract.py`, `pagination.py`, `geometry.py` (other writers). Do not re-pin goldens.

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
