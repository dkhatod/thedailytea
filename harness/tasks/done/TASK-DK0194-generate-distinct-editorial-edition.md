---
id: TASK-DK0194
title: "Generate distinct editorial edition studies"
owner: "Dhruv Khatod"
branch: ""
base: "b095e65dc1cc3bc6e99b437958ef677f5a590130"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-08"
---

## Goal

Build a workbench experiment that generates contrasting cohesive editorial editions from varied material and makes the visual and content decisions reviewable.

## Non-goals

No production composition or reader contract changes, inferred semantic themes, or unsupported claims of editorial quality.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Explore visibly different but cohesive edition objects, procedurally composed from variable material; use eligible supporting stories and briefs on sparse pages where available.
- **Questions asked:** Owner chose visibly different objects for exploration and more eligible support on sparse pages; approved an iterative workbench experiment. On learning the production reader cannot render the voice, owner approved a clearly labeled experimental view alongside it, with production fidelity explicitly unproven.
- **Beyond the ask:** Compare multiple corpora, preserve coverage, explain decisions, and distinguish mockups from generated output.
- **Raw material:** Existing workbench and corpus; docs/paper-page-design.md, docs/editorial-direction.md, editorial-rhythm analysis, and approved three-page local study.
- **Method and tools:** Inspect existing seams and reuse the simplest workbench workflow; write failing tests before implementation; inspect generated pages in a browser.
- **Independent proof:** Automated tests for determinism, content coverage and sparse/fallback cases; browser-rendered comparisons and owner visual review.
- **Rewritten ask:** Generate and compare coherent, visibly different editorial editions with measured placement and useful supporting content, without changing production contracts.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect existing workbench architecture, renderer capabilities, and test corpus.
2. Design and test a clearly labeled experimental view alongside the production reader, exposing distinct voices and content-led layout without claiming production fidelity.
3. Render varied editions, measure defects, and present limitations for review.

## Progress
- 2026-11-08: Owner approved an experimental renderer alongside the production reader. Added an opt-in HTML study that reflows the existing three scored editions in three fixed voices and groups consecutive briefs. This is an initial visualization, not a new voice-aware composer. On the synthetic corpus the browser showed 12 of 24 pages grow beyond the 920px minimum. Visual-page measurement, varied-corpus review, and iteration toward the approved three-page study remain open.

## Recall
### 2026-11-08T06:45:34+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-08T06:45:34+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Experimental renderer: scripts/composition_workbench/visual_study.py
- Generated local view: http://127.0.0.1:8766/visual-study.private.html?v=2
- Workbench instructions: scripts/composition_workbench/README.md

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: PYTHONPATH=backend uv run pytest scripts/composition_workbench/tests -q
  result: 66 passed
- kind: command_ran
  command: uv run ruff check scripts/composition_workbench
  result: pass

## Blockers
- Reflow does not preserve measured page geometry; 12 of 24 synthetic-corpus pages exceed the minimum height. Voice-aware measurement and page composition are not implemented.

## Terminal Status
- **Current state:** IN_PROGRESS; initial diagnostic view only.
- **Next action:** Measure experimental voices and develop composition that fits the resulting typography before claiming fixed-page output.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
