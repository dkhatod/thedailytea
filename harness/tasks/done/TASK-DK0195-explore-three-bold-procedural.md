---
id: TASK-DK0195
title: "Explore three bold procedural editorial directions"
owner: "Dhruv Khatod"
branch: ""
base: "b095e65dc1cc3bc6e99b437958ef677f5a590130"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "harness"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-08"
---

## Goal

Build and compare three new bold editorial directions in the composition workbench using synthetic material, while distinguishing visual simulations from measured production-reader output.

## Non-goals

Do not change the production composer, selection, frozen-edition contracts, reader settings, or private data. Do not claim image quality or thematic personalization from dimensions alone.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner wants three additional artistic directions in the workbench, not copies of another experiment or a production overhaul. Prior exposure to existing workbench ideas cannot be undone.
- **Questions asked:** The owner chose a procedural edition plus a visual language, synthetic material first, and then requested three additional directions grounded in our approved mockups.
- **Beyond the ask:** Compare whole issues, preserve authored lead intent, and expose honest limits and image-free fallbacks rather than optimizing isolated covers.
- **Raw material:** The owner's approved seven mockups, `docs/editorial-direction.md`, the synthetic workbench corpus, workbench interfaces and tests, and the existing composition contracts.
- **Method and tools:** Write a standalone artistic brief before inspecting integration; use test-first changes, workbench output, and browser inspection.
- **Independent proof:** Automated workbench tests and visual inspection of generated synthetic editions; measured reader output and reflowed illustrations must be labeled separately.
- **Rewritten ask:** Create three distinct, bold, coherent whole-edition workbench directions inspired by the approved mockups, with truthful constraints, reusable inputs, and a reviewable comparison.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Frame three directions from the approved mockups, then inspect integration and existing work.
2. Add tested experimental directions without altering production contracts or overwriting ongoing work.
3. Generate and inspect the synthetic editions; record limitations and verification.

## Progress
- Wrote `harness-local/experiments/editorial-rhythm/three-new-directions-brief.md` before inspecting the workbench interface for this iteration.
- Added a separate unpaginated, reflowing artist-study renderer and opt-in workbench flag. All three directions use authored item order; a missing lead image falls back to text. The generated study uses the synthetic corpus and does not claim measured pagination or production fidelity.
- Inspected the three opening treatments in Chrome. The browser reported three directions, 36 rendered article instances, the same opening item in each, and no broken images on the synthetic scenario.
- The owner rejected the continuous unpaginated presentation and chose measured pages over approximate page breaks. Added three named geometry probes using the production layout stage and workbench's real reader. The synthetic browser dashboard reports all pages fit without clipped placements for all three probes. These vary measured block widths only: the ink field, image/title composition, and edition-wide visual voices are not represented. The requested measured artistic treatments are therefore not yet complete.

## Recall
### 2026-11-08T07:03:04+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-08T07:03:04+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `scripts/composition_workbench/artist_studies.py` and `scripts/composition_workbench/tests/test_artist_studies.py`
- `scripts/composition_workbench/experiments/measured_artist.py` and `scripts/composition_workbench/tests/test_measured_artist.py`
- `/tmp/dailytea-three-directions/artist-studies.private.html` (synthetic local output)
- `harness-local/experiments/editorial-rhythm/three-new-directions-brief.md` (local design brief)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: PYTHONPATH=scripts:backend uv run pytest scripts/composition_workbench/tests -q
  result: pass (84 tests after measured geometry probes)
- kind: command_ran
  command: make verify-fast
  result: pass on measured-geometry revision (1241 backend/harness tests, 6 skipped; Svelte check clean)
- kind: file_exists
  path: scripts/composition_workbench/artist_studies.py
- kind: criterion_met
  criterion: Three distinct synthetic editorial directions are available in the workbench.
  evidence: The generated local study contains three directions and 36 article instances; the workbench test suite passes.

## Blockers
- The measured reader cannot yet reproduce the proposed ink field, image/title pairing, or edition-wide voice. A measured representation and reader treatment require design and verification.

## Terminal Status
- **Current state:** In progress: measured geometry probes are available, but the three artistic treatments are not implemented in the measured reader.
- **Next action:** Align on a measured representation and reader for the visual treatments, then verify them page by page. Do not claim the geometry probes reproduce the art studies.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
PYTHONPATH=scripts:backend uv run pytest scripts/composition_workbench/tests -q
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
