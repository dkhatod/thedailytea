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
- Caller-scoped container guard added; default atomic guard still rejects the full-page nested-control label.
- Primary: 7 detected/selected, 5 blocks removed, 0 added, 0 editorial losses, 5 pages/5 placements both.
- Full page Pragmatic: nested-control label now removable; 7 selected, 1 residual sponsor image removed, text unchanged, 12 to 11 pages.
- Platformer: 6 detected/selected; all 5 annotated ads already absent in baseline; 0 incremental blocks.
- Read Max: 7 detected/selected; 6 blocks removed, 0 added; editorial retained; 10 to 9 pages; rendered baseline A3/A4 sponsor gone in derived A9/A10.
- `make verify-fast` blocked by unrelated untracked `scripts/composition_workbench/plan.py` lint errors; targeted scratch tests pass.

## Recall
### 2026-11-09T18:29:03+00:00 plugins: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/scratch/cactus-platformer/pre_extraction_sponsors.py`
- `harness-local/scratch/cactus-platformer/element_evidence.py`
- `harness-local/scratch/cactus-platformer/test_pre_extraction_sponsors.py`
- `harness-local/scratch/cactus-platformer/corpus-v1/annotations.json`
- `harness-local/scratch/cactus-platformer/corpus-v1/pre-extraction-results.json`
- `harness-local/scratch/cactus-platformer/corpus-v1/sponsor-reader-results.json`
- `harness-local/scratch/cactus-platformer/PRE-EXTRACTION-SPONSOR-REPORT.md`
- `harness-local/scratch/cactus-platformer/SEPARATE-INVESTIGATIONS.md`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: PYTHONPATH=harness-local/scratch/cactus-platformer:. uv run python -m unittest -v test_pre_extraction_sponsors test_element_evidence
  result: pass (21 tests)
- kind: command_ran
  command: PYTHONPATH=harness-local/scratch/cactus-platformer:. uv run python harness-local/scratch/cactus-platformer/evaluate-pre-extraction-sponsors.py
  result: pass (primary 5 blocks removed; Read Max 6)
- kind: command_ran
  command: PYTHONPATH=harness-local/scratch/cactus-platformer:scripts:backend:. uv run python harness-local/scratch/cactus-platformer/evaluate-sponsor-reader.py
  result: pass (5/5, 12/11, 14/14, 10/9 pages)
- kind: criterion_met
  criterion: primary Pragmatic feed still removes 3 paid paragraphs and 2 images with no editorial loss
  evidence: 62 to 57 blocks; 0 added; 0 editorial losses; 5/5 reader pages
- kind: criterion_met
  criterion: full-page nested-control label is removable without relaxing the default guard
  evidence: 7 selected; guard None; 12 to 11 pages; text hash unchanged
- kind: criterion_met
  criterion: Read Max paid run removed while following editorial is preserved
  evidence: 43 to 37 blocks; 0 editorial losses; rendered derived A9/A10 has no sponsor strings and retains Greetings from Read Max HQ
- kind: command_ran
  command: make verify-fast
  result: fail on unrelated untracked scripts/composition_workbench/plan.py (RUF002, E501)

## Blockers
- `make verify-fast` fails on unrelated untracked `scripts/composition_workbench/plan.py` lint errors. Targeted scratch tests and evaluations pass.

## Terminal Status
- **Current state:** IN_PROGRESS; scratch refinement and report complete. Not mergeable until the unrelated lint blocker is resolved by its owner.
- **Next action:** Review the Read Max annotation and expand to a blinded second new publisher.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
