---
id: TASK-DK0425
title: "Design an editorial grammar for curated editions"
owner: "Dhruv Khatod"
branch: ""
base: "a847280231183e3cb40bb2bee9c903ce8987deb6"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-18"
updated: "2026-11-18"
---

## Goal

Propose an editorial layout grammar that gives a reader a clear path through a personal edition. Specify contrasting page treatments, when each earns its place, and how to compare them.

## Non-goals

Do not change the product, page kit, settings, or accepted ADRs. Do not claim a visual result without a reader artifact.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** This is an exploration request. Moodboards and video pages are examples, not a mandate to ship new formats.
- **Questions asked:** The owner asks for artistic range with a clear reading path. Present candidates for their choice before any build.
- **Beyond the ask:** Edit the sequence and each supporting item's relationship to its lead, not just the silhouettes of pages.
- **Raw material:** Use the manager handoff, source-only page kit, live spread grammar, and the reported News-grid failure. Use frozen real source snapshots for a later proof.
- **Method and tools:** Define eligibility, reading order, and fallback for each proposed treatment. Plan a same-material comparison at both widths.
- **Independent proof:** In a later blinded comparison, readers identify the first item, explain a meaningful adjacency, and locate the next action. Use the existing critics separately for integrity.
- **Rewritten ask:** Design a finite personal magazine with bold page treatments that respond to the day's material. Give each treatment a reason to exist and a reversible fallback. Define a comparison that can reject the design.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The owner can choose the scope of a layout proof without accepting a product change.
- **Plausible failure:** A compelling spread hides weak relationships, poor phone order, or a monotonous issue.
- **Falsifier:** Hold selection and order fixed for the visual comparison. Test the full run and count recall of the lead, relation, and next action on both widths.

## Plan
1. Read the manager handoff, current design, and page kit.
2. Define how each treatment competes with a plain page and how treatments combine across an edition.
3. Offer scope choices and a frozen-input proof before any implementation.

## Progress
- 2026-11-18: Read the manager handoff, page kit, approved spread direction, and crowned-cast proposal. Drafted an owner discussion note with two expressive treatments and a plain reference.

## Recall
### 2026-11-18T23:17:21+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/agent-workflow/editorial-grammar-dk0425.md` — local owner discussion note, not a product specification.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The proposal defines when a page treatment is fit to print and what to use if it is not. | `harness-local/agent-workflow/editorial-grammar-dk0425.md` → treatment table and proof | Two expressive treatments, one plain reference, and a fixed-material comparison. | No rendered comparison, reader result, or product change. |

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
- The owner must pick a visual proof before any build.
- The docs-only gate is blocked by the unanswered Definition in the pre-existing `TASK-DK0414-the-contents-indexes-the.md`. The retry failed at the same check. Do not edit the other active task here.

## Terminal Status
- **Current state:** Proposal ready for owner discussion. Harness review gate blocked. No product code changed.
- **Next action:** Choose whether to compare both art directions or prove the plain reference alone.
- **PR:** None.
- **Merge commit:** None.

## Verification

Docs-only gate: `uv run harness/bin/harness.py task update TASK-DK0425 --status READY_FOR_REVIEW --docs-only` ran `make verify-docs` twice. Both attempts stopped at `harness check --fail-on-seam` on the Definition of `TASK-DK0414`. Scrub and harness tests did not run. No visual evidence was collected.
