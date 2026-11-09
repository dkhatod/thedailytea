---
id: TASK-DK0204
title: "Audit saved article reader output"
owner: "Dhruv Khatod"
branch: ""
base: "7a95b4d5583578c76e123d1d9033f94633243c35"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Audit seven saved articles from source DOM through the real reader, and measure whether reversible scratch exclusions improve on the baseline without editorial losses.

## Non-goals

No production changes, new models, publisher-specific sanitizer rules, or expansion of sanitizer behavior.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner requests an audit of the seven already annotated saved snapshots, not more collection or a new detector; rendering means the actual application reader, not token matching.
- **Questions asked:** None needed — the owner specified the approach and boundaries.
- **Beyond the ask:** Expose missing provenance and uncertainty rather than treating lexical matches as proof of identity or safety.
- **Raw material:** Original saved HTML, snapshot-bound annotations, pipeline code, real reader, and previous scratch reports.
- **Method and tools:** Trace exact source identities through conversion, extraction, composition, and browser rendering; compare reversible audited exclusions against baseline.
- **Independent proof:** Reproducible outputs and actual rendered DOM or screenshots, with exact source identities and explicit unverified cases.
- **Rewritten ask:** Produce a reproducible, honest end-to-end inventory of editorial losses and surviving promotions, and quantify any safe incremental benefit of existing scratch exclusions.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect prior reports, annotations, and actual pipeline and reader.
2. Trace exact element survival and inventory residual ads in rendered output.
3. Evaluate reversible exclusions, verify results, and record limitations.

## Progress
- Audited frozen stage matches and captured six diagnostic workbench reader runs. The Verge run produced no edition; the residual inventory and disclosure-safe exclusion comparison remain incomplete.

## Recall
### 2026-11-09T17:40:34+00:00 ingestion: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-09T17:40:34+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/scratch/cactus-platformer/READER-AUDIT-IN-PROGRESS.md`
- `harness-local/scratch/cactus-platformer/corpus-v1/stage-identity-audit.json`
- `harness-local/scratch/cactus-platformer/corpus-v1/reader-capture-audit.json`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: PYTHONPATH=harness-local/scratch/cactus-platformer:. uv run python -m unittest -v test_element_evidence
  result: pass (9 tests)
- kind: command_ran
  command: PYTHONPATH=. uv run python harness-local/scratch/cactus-platformer/audit-stage-identities.py
  result: pass (7 snapshots; identity correspondence remains approximate)

## Blockers
- The Verge diagnostic composition produced no edition. Source-to-render identity is not retained by the block converter; complete residual-ad review and disclosure-safe exclusion comparison remain open.

## Terminal Status
- **Current state:** IN_PROGRESS; audit incomplete.
- **Next action:** Resolve the Verge composition blocker; finish complete source and reader review, then evaluate safe exclusions.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
