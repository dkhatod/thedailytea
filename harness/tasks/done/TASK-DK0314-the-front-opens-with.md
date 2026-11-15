---
id: TASK-DK0314
title: "The front opens with the story, not the publisher's promos"
owner: "Dhruv Khatod"
branch: ""
base: "cb363780a315ad0a357c5cd67fafaf7639cef01c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A story's opening is its **own** opening. A publisher's promotional run that sits between a story's first paragraph and its
sections is held with a reason, so the front page spends its best position on the story a reader came for.

## Non-goals

- Whether promos print at all. They do, in the tail, labelled (`DK0288`, `DK0312`).
- Any fill or grid work (`DK0271`, `DK0313`).
- Judging a promo by its words. The evidence is structural: a link line, a subscription ask, a "our guide is here" line, and
  the fact that it sits **before** the story's first section mark.

## Definition

**Reading.** A reviewer, opening the slice: *"Page 1 … the material given that prominent position is publisher promotion, not
the story promised by the headline."* Measured on `long-read` A4 page 1 (`ranges [(0,4)]`, 37% full):

| block | text |
|---|---|
| 0 | "Our interviews with Adam Sandler, Emma Cline, Nathan Fielder…" — **the story's own opening** |
| 1 | "Mach 3+ city intel for traveling the entire planet **is here.**" |
| 2 | "Our newly revamped, comprehensive guide to 'Beautiful Life-Improving Spyplane Staples'… **is here.**" |
| 3 | "Our guide to the best natural-fiber activewear **is here.**" |
| 4 | "Blackbird Spyplane is a subscriber-powered independent miracle. No ads, no spon…" |

So the story opens, and then the page hands its most prominent remaining space to four promotional lines before the first
section mark. This is not a suitability judgement about words: it is a **position** fact — the run sits between the opening
paragraph and the story's first section, and it is a *link line* run, which the media evidence already distinguishes.

**Assumptions.** (1) A promotional run before a story's first section is **not part of the story**, whatever its words; the
section mark is the story's own structural evidence of where it starts. (2) Holding is not deleting: the blocks print in the
tail (or are held with a reason) and the ledger accounts for them. (3) The rule must not fire on a legitimate in-line link
inside a paragraph — only on whole blocks that are link lines or subscriber asks.

**Ambition.** Goal beyond the goal: the front page is the story's invitation, and no publisher's own advertisement ever
occupies a story's best position.

**Rewritten ask.** Hold a promotional run that sits between a story's opening and its first section: record it with a reason
naming the position rule, keep the blocks accounted, and print them where a publisher's material belongs — the tail, labelled.
Then assert the front's first printed block after the opening is the story's own text.

**Falsifiers.**

1. `long-read` A4 page 1: blocks 1–4 do not print before the first section; the story's opening is followed by its own section
   text, and the page's fill rises as a consequence (report the number).
2. Every block of that run is still accounted: printed in the tail, or held with a code — `body.omitted` stays empty.
3. An in-line link inside a paragraph is untouched (a sentence with a link is still a sentence).
4. The reason names the position: `{position: "before-first-section", run: [1,2,3,4]}` or equivalent, and the code is registered.
5. A story whose opening is genuinely a link line (a pointer) is not emptied — say which rule protects it.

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

1. Reproduce: page 1 holds blocks 0–4 and ends at 37%.
2. Implement the position rule where a story's opening run is decided; hold the run with its reason.
3. Assert the five falsifiers on all snapshots; report the fill change.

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
