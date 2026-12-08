---
id: TASK-DK0327
title: "a publisher's own promotion is not the paper's content"
owner: "Dhruv Khatod"
branch: ""
base: "31f0cb72d26eb0ec23b0de73e3e9b530645cef16"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A publisher's own promotion is **not the paper's content**. The closing run the plan labels
`Also from this publisher` stops printing, and the plan records why.

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** The owner's ruling today, verbatim: *"can we remove also from this publisher — it doesn't add anything and
kinda reads like an ad and asks u to leave the newspaper to read that."*

The run is the source's own engagement furniture: a label the paper invented, then a pitch to read the publication's other
interviews, with links **out of** the paper. Today it prints in the best space on the last page, under a heading the paper
wrote for it.

**Assumptions.** (1) **A destructive decision needs two independent facts** (`evidence-discipline`): the block's **shape** is
a promotion (`trailer.promo_evidence`) *and* its **position** is a closing run of the same publisher. Neither alone deletes
anything. A third fact may strengthen it — every part links away from the paper — but two are enough and must not share a
source. (2) **A picture's credit is not part of the promotion**, even when it sits inside the run's span: the credit belongs
to the picture above it and stays. (3) The omission is **recorded** — `excluded.publisher-promo {position: "closing"}`, or the
existing `excluded.promo-run` with a position parameter — because a run removed without a record is a silent omission.

**Rewritten ask.** `trailer.py`'s position rule extends from "between the opening and the first section" to **"and a closing
run of the same publisher"**, gated by the same two facts; the plan excludes the run and records it; the picture's credit and
any genuine closing matter stay. The page count drops and the last page keeps its own text.

**Ambition.** Goal beyond the goal: the paper stops carrying the platform's advertising in its own voice — and the rule that
does it is the same rule that keeps a real closing line, so neither is a special case.

**Falsifiers.**

1. **`image-heavy` and `long-read` print no `Also from this publisher` label and no run under it**, and the plan records the
   exclusion with its position and the blocks it covered.
2. **The picture's credit survives**: `In her natural habitat | Getty` still prints with its picture, on the same page or with
   the `credit.separated` record — it is not swept up by the run's exclusion.
3. **A genuine closing line survives**: a fixture whose closing run is the writer's own text (no promo shape, or no link out)
   **prints**, with no exclusion record. Both directions, or the rule deletes whatever is last.
4. **Nothing is silently lost**: every excluded block appears in the plan's `exclusions` with its reason; the ledger's counts
   close.
5. **The page count changes only by what was removed** — report the before/after count per shape, and no page ends over its box.

**Doc trigger.** `backend/app/composition/` is **gated**: this needs an ADR — draft `docs/adr/0085-a-publishers-promotion-is-not-the-papers-content.md`
(proposed, for a human to merge with the code), citing ADR-0079's rule that a label locates a boundary and locating is not
authority: here the *second fact* is what authorises the omission, and the ADR must say so explicitly.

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


**Follow-up, found by the pin re-derivation (2026-11-11):** `segments.LABELS` no longer holds a `KIND_CLOSING` key, and
`region_label`'s docstring still says it does — so a reader-visible string is described in prose and absent in data. Either the
key returns (if a closing run may still print under a label) or the docstring and every reader of that key say plainly that a
promo run prints under no label at all. The test that found it:
`test_the_run_that_keeps_the_recommendations_does_not_take_the_item_title`.


**Second finding (2026-11-11, from the owner reading the paper): the author's own sign-off is the same class.** At the end of
`item-12` the writer signs off with a self-promotion — *"Those good posts"* — pointing at their own other work. It is not the
platform's furniture and not a sponsor's: it is **the author's closing run**, and it reads like an ad inside the story. It needs a
position fact (a closing run at the end of the item, after its last substantive block) *and* a shape fact (a pointer to the
author's other work — their own links, a subscribe line), and it is **excluded with a record**, exactly as the publisher's chip is.

**Third finding: the banner still prints mid-item.** `image-heavy`/`long-read` page 14 carries three pictures, one of them
`Plaid-Mock--1100x100---21-.png` — the **1100×100 banner**. The banner rule fires at an *item head* or inside a *sponsor run*; a
banner that sits in the middle of the item therefore survives. Add the third position fact: **a banner's aspect alone is enough to
defer it to the end of the item's pictures** when its aspect is ≥ ~8:1 and it sits between prose — or state why an 11:1 strip in
the middle of a story is legitimate.

## Plan

1. The two facts, named, then the position rule extended for a closing run.
2. The exclusion and its record; the credit kept out of it.
3. The ADR draft; the five falsifiers, including the genuine-closing-line direction.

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
