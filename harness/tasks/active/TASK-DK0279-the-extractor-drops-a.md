---
id: TASK-DK0279
title: "The extractor drops a link-only paragraph, and its text with it"
owner: "Dhruv Khatod"
branch: ""
base: "dd484321b8202408f4fdfb6581a99ed3db9cc391"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A paragraph whose whole content is a link reaches the payload with its text, on long bodies as on short ones. Nothing the
reader would have seen is dropped by the extractor, and nothing prints differently.

## Non-goals

- Deciding whether a link line is promotional (`TASK-DK0273`'s evidence, and a separate suitability decision).
- Changing the block shape `TASK-DK0273` landed.
- Re-freezing the existing snapshot: its material was extracted before this fix and is reported as a known loss.

## Definition

**Reading.** `TASK-DK0273`'s trace found a second frontier that hurts more than the href loss: for a body over 200
characters, extraction runs through `trafilatura.extract(..., include_links=False)`, which removes an anchor **and its
text**. A paragraph that is nothing but a link therefore never becomes a block — the newsletter link line the whole
thread is about. An inline link inside a sentence survives. Pinned by
`test_a_link_only_paragraph_is_still_lost_to_the_extractor` and raised as Q105.

**Assumptions.** (1) Keeping the text and dropping the target is strictly better than dropping both, and it is what the
short-body path already does. (2) `include_links=True` changes what the extractor emits, so the matching and stripping
that follow it must be proved unchanged on a body with inline links.

**Ambition.** Goal beyond the goal: the engine never loses a sentence a reader would have seen, whatever shape the source
wrapped it in.

**Rewritten ask.** Extract with links included on the long-body path, strip the markup for matching exactly as today, and
prove that (a) a link-only paragraph now becomes a block with its text, (b) an inline link's paragraph text is
byte-identical to before, (c) no other block count or text changes on a fixture corpus.

**Falsifier.** `test_a_link_only_paragraph_is_still_lost_to_the_extractor` inverts to a kept block with its text; a
before/after diff of every block's text on three fixture bodies (link-only, inline, mixed) shows changes only in the
first; and the frozen snapshot's known loss is stated, not silently "fixed".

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

1. Reproduce the loss on a >200-character body.
2. Switch the long-body extractor to keep links, strip for matching, and re-run the fixtures.
3. Assert the three comparisons above; mark the frozen snapshot's loss as known in the task's Artifacts.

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
