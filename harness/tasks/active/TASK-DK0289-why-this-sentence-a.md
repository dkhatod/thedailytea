---
id: TASK-DK0289
title: "Why this sentence: a device states its selection"
owner: "Dhruv Khatod"
branch: ""
base: "b75966b32303b3d041199fd61761207f0eebb403"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A device — a pull quote, a figure, a margin note — records **why this one**, in the same structured form as a page break,
and the craft layer has the numbers it will need to set them. A design, not code.

## Non-goals

- Writing implementation code, changing the engine, or rebuilding artifacts.
- Choosing final typography. This names the tokens and the rule; M4 sets them.
- The banker. `repeat_cost` and absorption depend on it later.

## Definition

**Reading.** The owner asked whether pull quotes and numbers feel *curated* yet. They do not. What exists is legality, not
judgement: `quotation.QUOTE_WINDOW = (90, 190)` admits any verbatim sentence of that length, and the plan records
`quote.verbatim-sentence`, which asserts the sentence really is in the text. A figure is refused without context
(`figure.number-with-context`). Placement and charge are structured and tested. So the engine decides *where* and *what it
costs*, and never *why this sentence*.

**Assumptions.** (1) A quote's word count is not a reason; a reason names what the sentence does for the story. (2) The
craft layer's numbers belong to the stance (ADR-0071 §5: ten-step scale, 15px/1.5 body, justify above a 2.4in measure,
hanging punctuation, pictures on baselines), not to a stylesheet. (3) The surface is a renderer, not the product reader.

**Ambition.** Goal beyond the goal: the second glance is earned — a device prints because it carries something the body
cannot, and the plan can say what.

**Rewritten ask.** Propose, on paper: (i) a small closed vocabulary of **selection reasons** for each device kind, each
with what evidence in the text supports it and what would refute it; (ii) how a device that cannot state a reason is
refused rather than printed; (iii) the craft tokens a stance must carry for M4, with the range each may take and the one a
default stance should use; (iv) what the reader would see differently. Read `docs/adr/0071`, `docs/paper-north-star.md`,
`http://127.0.0.1:8852/directions-scale.html`, `quotation.py` and `devices.py` first.

**Falsifiers.**

1. Every proposed reason is decidable from the text the engine holds — no reason requires taste it cannot compute.
2. Each reason comes with a counterexample that must NOT qualify, so the vocabulary cannot degenerate into "any sentence".
3. The token list names a default for each, and every default is traceable to a direction sheet or the north star.
4. The proposal says what it does *not* decide (typography, absorption), so M4 cannot mistake a design for a decision.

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

1. Read the four sources; record what each already decides.
2. Write the reason vocabulary with evidence and refutations; the refusal rule; the token list with ranges.
3. State the reader-visible difference and the open questions, as a note in the task's Artifacts.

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
