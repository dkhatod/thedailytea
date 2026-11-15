---
id: TASK-DK0331
title: "a banner is not a picture, and a numeral is not a paragraph"
owner: "Dhruv Khatod"
branch: ""
base: "9c3c61f193d623087563eac778d5c373fefbca1d"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Two things on `long-read` A4 page 9 are not content: an **ad banner** prints as a picture, and a **lone section numeral**
prints as a body paragraph. Neither is invented, and both make the page read as unedited.

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** The owner, looking at page 9 of `http://127.0.0.1:8853/scripts/slice/surface/…`:

> *"it has a powered by chargebee ad, and a floating paragraph: Today the speedrun hit another milestone…"*

**What is on the page** (plan `long-read` A4, page 9, `item-12`, region `continuation`, 6 rows):

| row | kind | what it is |
|---|---|---|
| 0 | image | `…/content/images/2026/10/Plaid-Mock--1100x100---21-.png` — a **1100×100 banner**, aspect ≈ **11:1**, the sponsor's ad slot |
| 1 | image | a shutterstock photograph — the story's real plate |
| 2 | paragraph | "This is a column about AI. My fiancé works at Anthropic…" — the author's disclosure |
| 3 | paragraph | **"I."** — a lone Roman-numeral section marker, printed as body text |
| 4 | paragraph | "A year ago, when OpenAI added parental controls…" |
| 5 | paragraph | "Today the speedrun hit another milestone ahead of schedule…" |

So the ad is **an image, not text** — which is why the sponsor-run exclusion (`excluded` blocks 25–29, "A MESSAGE FROM OUR SPONSOR" and its banner) did not catch it: the ad's banner at the **top** of the item is a separate picture, and no rule asks whether a picture is an advertisement. And the "floating paragraph" sits under a **stub numeral** that should never have been a paragraph of body copy.

**Assumptions.** (1) **Both are destructive decisions and need two facts** (`evidence-discipline`): a banner is *extreme aspect* **and** *position* (before the item's first text, or inside a sponsor run); a lone numeral is *a numeral alone* **and** *a section boundary around it*. (2) A banner is excluded **with a record**, never dropped silently: `excluded.sponsor-banner {block, aspect, at}` or an equivalent code. (3) A section numeral becomes `kind: heading` (18px subhead step, ADR-0084 §2) — it names a section and must not look like a stray word.

**Rewritten ask.** A picture whose aspect is a **banner** (≥ ~6:1) and whose position is at an item's head or inside a sponsor run is excluded with its reason; a paragraph that is **only** a numeral or a numeral plus a mark is a `heading`, not body text. Both are recorded, both are tested in both directions.

**Ambition.** Goal beyond the goal: the paper stops carrying advertising as if it were the story, and a numbered section looks like a section rather than a typo.

**Falsifiers.**

1. **The banner does not print**: `long-read` A4 page 9's first row is the story's own plate, and the plan records the banner's exclusion with its aspect and block.
2. **A real wide picture is not excluded**: a fixture with a genuine 16:9 photograph at an item's head **prints** — the rule is about a banner's aspect *and* position, not about width.
3. **A banner inside body text** (not at the head, not in a sponsor run) is reported, not silently deleted — name which of the two facts is missing.
4. **"I." is a heading**: it is `kind: heading` in the plan, draws at the subhead step, and the paragraph after it is no longer under a stub.
5. **A numeral that is a real sentence** ("I. was not there.") stays a paragraph — the rule is the numeral *alone*.
6. **Mutation**: remove the aspect term → falsifier 1 red; remove the position term → falsifier 2 red; remove the numeral rule → falsifier 4 red.

**Doc trigger.** `backend/app/composition/` is gated: extend ADR-0085 (a publisher's promotion is not the paper's content) or draft an amendment — an **advertisement's picture** is the same class as its text.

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

1. Read `trailer.py`'s `promo_evidence` and the picture rules before adding anything; one detector, not two.
2. The banner: two facts, an exclusion with a record, and the fixture in both directions.
3. The numeral: `subheads.is_subhead`'s sibling — a numeral alone at a section boundary is a `heading`.
4. Report the before/after rows on page 9, per shape.
5. Do not touch `contract.py`, `geometry.py`, `furniture.py`, `pagination.py`, `plan.py`, `voice.py` (other writers).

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
