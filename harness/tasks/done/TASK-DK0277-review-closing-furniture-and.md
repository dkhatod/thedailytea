---
id: TASK-DK0277
title: "Review closing furniture and rendered slice"
owner: "Dhruv Khatod"
branch: ""
base: "7ff1ff5039bcfe43eff9b3798c6e34c0139727e9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

<!-- Adopted by the manager from a delegate's report: a delegate names a second defect, it does not open a task. The
     content was worth keeping, so it is kept here, with the manager as owner. -->

## Goal

Review commits 0ada00b and 3f9c5b0 against actual block dispositions and the rendered slice. Report actionable defects and the limits of the evidence.

## Non-goals

Do not change composition code, other contributors' work, or the owner's editorial policy.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Review the named commits, not concurrent edits. Treat the surface as an intermediate witness, not the reader.
- **Questions asked:** None needed — the review target and surface are explicit.
- **Beyond the ask:** Probe neighboring cases and the classifier-to-renderer handoff, not just the reported example.
- **Raw material:** The commit diffs, source blocks, tests, plan outputs, ADR 0079, and rendered slice.
- **Method and tools:** Inspect the parent and commits, run focused reproducible probes, and inspect the surface in isolated Chrome.
- **Independent proof:** A concrete input, execution result, and code path must support each defect; a browser must support each visual claim.
- **Rewritten ask:** Independently review the trailer change and page surface, identify actionable regressions and evidence gaps, and distinguish editorial judgment from implementation proof.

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

- **Consumer and outcome:** A reader should receive story text and pictures without platform furniture or silent loss.
- **Plausible failure:** A per-block classifier can still delete content, or a plan can disagree with the rendered page.
- **Falsifier:** Probe real and adjacent blocks against the named commit and compare plan dispositions with the browser surface.

## Plan
1. Inspect named commits and policy.
2. Probe actual and neighboring inputs.
3. Inspect the browser surface and report evidence.

## Progress
- 2026-11-11: Reviewed the named commits, probed the parent and current code, and inspected the intermediate surface. Shared artifacts changed during review; their generator was not independently established.
- 2026-11-11: Reviewed 7b26246 in an isolated git archive. A three-part editorial line remains falsely excluded, and the inverse witness still calls the production predicate. Page records mix reserve-adjusted and unadjusted space in the proposed diagnosis.

## Recall
### 2026-11-11T13:14:54+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Review target: `0ada00b` and `3f9c5b0`.
- Browser captures: `/tmp/tea-slice-front.jpg` and `/tmp/tea-slice-page3.jpg` (local temporary files).

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| A short ordinary sentence can be excluded as platform furniture. | `PYTHONPATH=backend uv run python` with the segment test helpers and `Share prices fell 12% after the announcement.` | Excluded at block 1; the same probe using `git archive 0ada00b^ backend` printed block 1. | Does not establish its frequency in production. |
| The shared A4 artifact changed during review. | `uv run pytest backend/tests/test_composition_dispositions.py backend/tests/test_composition_segments.py -q` | First run 17 passed; after a concurrent rebuild 16 passed, one failed because A4 has 12 pages, not 11. | Does not establish that the reviewed commit originally produced 12 pages. |
| The current intermediate front prioritizes promotional material. | Isolated Chrome at the supplied URL, 1500px viewport. | The first five paragraphs promote the publisher; the story begins below them. | Does not prove the production reader behaves the same. |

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
- The focused test currently fails on concurrently rebuilt shared artifacts. The review does not modify the other contributor's artifacts or code.

## Terminal Status
- **Current state:** Review findings reported; the focused suite currently has an artifact-count failure.
- **Next action:** Coordinate revision-bound artifacts and address the review findings.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
