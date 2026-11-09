---
id: TASK-DK0206
title: "Refine pre-extraction sponsor sanitizer with closed evidence runs"
owner: "Dhruv Khatod"
branch: ""
base: "3e20685b3d9bc53c2fad4385bea972d5673ae648"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Refine the scratch pre-extraction sponsor prototype so closed evidence runs, not per-paragraph CTAs, drive detection; nested label controls are handled by a caller-scoped guard; and a new annotated publisher confirms paid removal beside preserved editorial.

## Non-goals

No production code, dependencies, publisher-specific selectors, ML classifiers, image models, extraction fixes, or Verge fixes.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** “Mixed window” means a sponsor island inside a container that also holds editorial content; the island boundary is established by paid links, not by the parent tag.
- **Questions asked:** None needed — the owner specified the approach and the no-production boundary.
- **Beyond the ask:** Treat removal as a proof obligation over a closed region and report abstention as a result, not a failure to hide.
- **Raw material:** Original Pragmatic feed/full-page HTML, Platformer sponsor window, Read Max sponsor run plus following editorial, real reader captures.
- **Method and tools:** Source-DOM evidence graph, closed runs, label-container guard, disclosure coupling, block/reader diff, exact audit records.
- **Independent proof:** Original bytes, exact removed-block set, ordered editorial identities, reader text/images, composition, and independent annotations.
- **Rewritten ask:** Improve sponsor coverage with closed evidence and nested-control handling, then evaluate primary, Platformer, full-page Pragmatic, and a new annotated publisher without production changes.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Refactor detection to closed runs with attribution, paid-link, image and disclosure evidence.
2. Add caller-scoped container guard for label wrappers with nested controls.
3. Annotate and evaluate Read Max alongside primary, Platformer, and full-page Pragmatic.
4. Report detection, removal, abstention, false negatives, editorial losses, and reversibility.

## Progress
- Abstract model fixed: sponsor removal is a closed-region proof, CTA is evidence, disclosure is coupled.
- Read Max saved as the new publisher; its paid run is immediately followed by editorial text.

## Recall
### 2026-11-09T18:29:03+00:00 plugins: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Scratch module, tests, annotated corpus, evaluation JSON, reader captures, and report.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: PYTHONPATH=harness-local/scratch/cactus-platformer:. uv run python -m unittest -v test_pre_extraction_sponsors test_element_evidence
  result: pass
- kind: criterion_met
  criterion: primary Pragmatic feed still removes 3 paid paragraphs and 2 images with no editorial loss
  evidence: evaluation JSON and reader comparison
- kind: criterion_met
  criterion: Read Max paid run removed while following editorial is preserved
  evidence: evaluation JSON and reader capture

## Blockers
- none

## Terminal Status
- **Current state:** IN_PROGRESS.
- **Next action:** Refactor detection and run evaluation.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
