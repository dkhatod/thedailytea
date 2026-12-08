---
id: TASK-DK0359
title: "Design procedural full article slice"
owner: "Dhruv Khatod"
branch: ""
base: "b9868883d88f80470c7d726f885ebb8950db98c1"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-12"
updated: "2026-11-12"
---

## Goal

Design the first procedural, full-article composition slice and recommend a concrete architecture for owner review. Specify a real-reader path, evidence, boundaries, and alternatives.

## Non-goals

Do not implement product behavior, create a hand-composed mockup, redesign ranking, or decide article shortening or print policies.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Follow the north star and accepted alongside architecture. Intent is a candidate, not the mandatory design; the owner disliked its earlier presentation.
- **Questions asked:** The owner wants full articles initially, Broadside inspiration, flexible blocks and thumbnail choices, and no hand-made mockup. Defer ranking, trimming, and print policy.
- **Beyond the ask:** Design a paper that remains curated through long continuations and supports real material rather than a tailored demo.
- **Raw material:** North star, Broadside study, ADR-0072 and ADR-0082, actual intent and legacy source, existing configuration, and earlier evidence.
- **Method and tools:** Compare bounded evolve-intent, new-core, and hybrid options against an actual full-article slice. Consult a nuanced delegate and independently inspect the decision boundary.
- **Independent proof:** Require a reproducible real-reader slice, source coverage, attribution and browser controls, save/reopen, plus separate human creative review over more than one page.
- **Rewritten ask:** Recommend the smallest architecture that can procedurally compose a beautiful, configurable full-article paper, preserving future choices without designing a framework for them.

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

- **Consumer and outcome:** The owner and implementers need a design for actual procedural reader output, not a hand-composed study.
- **Plausible failure:** A planner passes tests but reader flattening, repeated page structure, missing content, clipping or archive drift spoils the edition.
- **Falsifier:** A real-reader output must account for source and avoid overlap; an intentional short page and a long continuation must remain valid. Compare multiple pages and preserve a legacy archive control.

## Plan
1. Record current owner choices, constraints, and seam recall.
2. Compare the smallest implementation routes against the exact full-article output and existing source.
3. Review the recommendation with the owner before product code or seam changes.

## Progress
- The owner approved moving to design and wants to evaluate real procedural output, not a mockup. Full articles remain for the first experiment.
- The owner selected the existing reader with a flexible page boundary and prefers newspaper text size as a composition input. Wrote `harness-local/agent-workflow/flexible-reader-design-proposal.md` as a proposed design. A local builder check reported; clarified existing dev mappings, ADR-0082 rung 2 versus a possible later rung, and composer selection versus stored-artifact reader dispatch. Production wire, archive semantics, and behavior when already composed editions cannot fit a later accessibility request remain open.
- Inspected the dev-only real-reader route on `b9868883` with a dirty tree, not a saved edition. Long-read A4 plan sha `2aa0f6f88e204b2fcd7afa44a3d290091c25693dbe1ba93c2c417bfddc5ce29f` and phone sha `c0994c8a855fecda25b5aa7d41b0d795a6c6b302840447c2a1e7bdf91d451131` were unchanged before/after the observation; the freezes are partial and build provenance is not established. Captures: `harness-local/agent-workflow/evidence/dk0359/tdt-dk0359-1440.jpg` and `tdt-dk0359-390.jpg`. At 1440 the reader shows the legacy nameplate and `--paper: #f5efe3`; the phone screenshot shows an oversized title and sheet content cut by the viewport in this state. DOM inspection measured a headline 370px scroll width within a 342px box. This is not a complete overflow audit or a saved-edition test. The dev server uses isolated port 14573 and remains available for owner review.
- The owner reviewed the output and reported excessive air gaps, lack of curation, reader constraints and an oversized headline that feels unrefined rather than artistic. Treat this as an experience failure; do not turn it into a universal fill quota or ignore legal intentional rest.

## Recall
### 2026-11-12T22:05:06+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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
Abandoned 2026-11-15: expired composition direction; any code it left goes at plan step 9 (owner approved archiving; manager call on the reviewed-but-unmerged files).
