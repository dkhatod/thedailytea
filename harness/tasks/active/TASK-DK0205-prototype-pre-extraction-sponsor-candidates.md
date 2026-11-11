---
id: TASK-DK0205
title: "Prototype pre-extraction sponsor candidates"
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

Prototype publisher-independent sponsor candidates from source DOM before extraction, and verify one confirmed residual case through reversible views and the real reader without production changes.

## Non-goals

No production sanitizer, publisher selectors, ML dependency, extraction-loss fix, Verge fix, or reader tracking change.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The primary regression is the current Pragmatic feed body, not the saved full page; the full page is a separate structural variant.
- **Questions asked:** None needed — the owner gave the approach and boundaries.
- **Beyond the ask:** Keep detection and removal separate, and withhold mixed windows rather than claiming partial ad removal.
- **Raw material:** Original feed HTML, DOM, existing evidence/view scratch code, actual extraction and reader captures.
- **Method and tools:** Source-DOM marker windows, CTA and image evidence, strict window accounting, existing reversible view guard, block diff and real reader capture.
- **Independent proof:** Exact block differences, source hash, empty-view restoration, audit records, baseline/derived reader comparison.
- **Rewritten ask:** Build and test a conservative pre-extraction candidate prototype, then report candidates, removals, retained ads, editorial losses, uncertainty and unchanged baselines.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Build candidate module and focused tests.
2. Run the Pragmatic feed regression through extraction, composition and reader.
3. Run other publishers and unseen issues; keep separate investigations out of the prototype.

## Progress
- Prototype implemented in scratch with 6 new tests and 9 existing view tests passing.
- Primary feed case selected 7 source nodes and removed 5 pipeline blocks; 0 added, 0 editorial losses, 0 paid text/images in the derived reader.
- Platformer and Verge windows withheld; Pragmatic full page blocked by non-atomic label; unseen Newcomer mixed content untouched.
- Separate extraction-loss, concatenation and navigation findings recorded without fixes.

## Recall
### 2026-11-09T18:22:12+00:00 plugins: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-09T18:22:12+00:00 ingestion: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/scratch/cactus-platformer/PRE-EXTRACTION-SPONSOR-REPORT.md`
- `harness-local/scratch/cactus-platformer/SEPARATE-INVESTIGATIONS.md`
- `harness-local/scratch/cactus-platformer/pre_extraction_sponsors.py`
- `harness-local/scratch/cactus-platformer/corpus-v1/pre-extraction-results.json`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: PYTHONPATH=harness-local/scratch/cactus-platformer:. uv run python -m unittest -v test_pre_extraction_sponsors test_element_evidence
  result: pass (15 tests)
- kind: command_ran
  command: PYTHONPATH=harness-local/scratch/cactus-platformer:. uv run python harness-local/scratch/cactus-platformer/evaluate-pre-extraction-sponsors.py
  result: pass (primary removed 5 blocks, added 0)
- kind: criterion_met
  criterion: reversible removal with no observed editorial loss in the primary feed case
  evidence: 62->57 blocks, 0 added, source unchanged, empty view exact, reader paid text/images gone

## Blockers
- Only one positive removal case. Full-page Pragmatic is blocked by its non-atomic label. Platformer window is withheld because 3 sponsor paragraphs lack a verified CTA. No claim of automatic-detection recall follows.

## Terminal Status
- **Current state:** IN_PROGRESS; scratch prototype and report complete, no production change.
- **Next action:** Decide whether full-page label containers warrant a guarded atomic form; expand to a blinded multi-publisher set.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
