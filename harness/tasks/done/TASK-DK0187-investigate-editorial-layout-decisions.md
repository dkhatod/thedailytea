---
id: TASK-DK0187
title: "Investigate editorial layout decisions from real stories"
owner: "Dhruv Khatod"
branch: ""
base: "4fb9574ab96bc8c303e7dce02e12aa938272e0c9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-08"
---

## Goal

Investigate how to produce editorial article layouts like the owner-aligned visual references from actual source material. Compare visual and composer constraints, then present evidence-backed approaches and an owner-aligned next experiment.

## Non-goals

No production implementation, new settings, automatic generated copy, model experiment, change to archived editions, or assumption that visual mockups approve a contract change.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner asks how to obtain expressive, coherent article layouts, not to reproduce seven templates. Direction 7 is a favored example, not the sole allowed direction. Existing section and archival contracts remain authoritative.
- **Questions asked:** Owner chose a combined approach: study real-content article treatments and trace the composer decisions and constraints needed to produce them, rather than starting exclusively with visuals or architecture.
- **Beyond the ask:** Study editorial hierarchy, content and image quality, continuity, reader agency, and reproducible decisions in dense, sparse, image-poor, and long-story cases. Distinguish visual promise from proven behavior.
- **Raw material:** `docs/paper-page-design.md`, `docs/editorial-direction.md`, referenced article mockups, existing composer, production reader, and previously approved local private article sample where appropriate.
- **Method and tools:** Compare example compositions with actual frozen layouts and measured reader; inspect existing capabilities and contracts; contrast simple viable approaches, tradeoffs and evidence gaps. Align before a new behavior or contract change.
- **Independent proof:** Owner review of visual comparisons plus future reproducible real-content and accessibility checks; do not equate a mockup with implementation proof.
- **Rewritten ask:** Determine how a newspaper composer can choose coherent article layouts grounded in source material and reader choices, and propose the smallest meaningful experiment to test that capability.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect article references, relevant existing tasks, current composition and rendering contracts.
2. Compare viable approaches and identify concrete decision and evidence gaps.
3. Present findings and align on a focused visual-plus-composer experiment before implementation.

## Progress
- 2026-11-08: Owner paused the embedding experiment and selected the combined visual-and-composer investigation.
- TASK-DK0184 already owns visual-direction exploration and implementation, so this task investigates the bridge from its owner-approved references to concrete composer decisions, without editing its files or repeating its visual studies.
- Inspected reference 7: equal-weight art and title, small typographic aside beside compact reading, and a quieter continuation. Its issue name, aside, continuation title, and mixed-media interruption are illustrative; they cannot be assumed to exist in source content or to be approved behavior.
- The current composer already enumerates measured layouts and scores fill, area hierarchy, and repeated sizes (`backend/app/composition/arrange.py`); it has look and role vocabularies (`looks.py`, `measure.py`) and stores presentation information. It does not follow that it can choose or measure all reference treatments.
- The prior authorized local sample contains 10 source items; 6 have at least one heading, and one has a structured quote. All 10 have image fields, but availability does not establish image quality, suitability, or rights. Sample is small and source-confounded.
- Owner selected a non-persisted measured comparison over visual-only mockups or architecture first. Compare two real long-story shapes: a strong usable image and an image-poor story, including openings and continuations. Preserve original story block coverage; TASK-DK0186 is a known preview blocker. Align separately on contract-sensitive changes.
- Reviewed `harness-local/experiments/editorial-rhythm/composition-analysis.md` at the owner's request. Adopt its distinctions: section candidates retain items before optimizing geometry, a visual identity is not automatically a meaningful theme, and manual treatments are a hypothesis rather than an automated system. Broaden eventual proof beyond two stories to quiet, sparse, multi-section and image-failure cases; do not claim the first comparison proves general quality.
- Owner approved ADR-0063. Retained the local analysis as research; added the non-duplicative treatment-testing guidance to `docs/editorial-direction.md`.
- Built private, non-persisted production-reader baseline fixtures for real cases 3 and 8. The fixed composer accounts for every original block in both (34 and 65 blocks respectively; 5 and 10 production-composed pages; no reported cuts). Verified the isolated reader loads each fixture.
- Built `harness-local/experiments/editorial-layout/measured-study.private.html`: a manually art-directed browser-measured simulation, separate from the production renderer. Case 3 compares a stacked cover with an image/title pairing; case 8 compares stacked and type-led treatments with no promoted cover. Case 8 has a poor cover image but may contain body images; it is not image-free. The simulation keeps source body order except manually promoted cover images, omits long summaries from opening furniture rather than clipping, and uses different geometry/type from production. It is not a production-composer result or equal-geometry page-count comparison.
- Browser diagnostics at a 900×1100 CSS page size report 3 and 3 pages for the case 3 simulations, 6 and 6 for case 8; all original block indices accounted for (with cover promotion), no unsupported or unplaceable blocks, no detected sheet/flow overflow, and no observed failed images. This does not prove source semantics, mobile layout, screen-reader behavior, or image suitability. Owner visual review and a production-measured treatment remain open.

## Recall
### 2026-11-08T04:01:19+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/reader/edition-art-directions.html` (especially reference 7); `backend/app/composition/arrange.py`, `looks.py`, `measure.py`; `frontend/src/lib/layout/page.ts`; private previous experiment artifacts in `harness-local/experiments/embeddinggemma/`.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- Pending investigation.

## Blockers
- none

## Terminal Status
- **Current state:** Two real-story browser-measured simulations and production-reader baselines exist for review; the experimental treatment is not produced by the production composer.
- **Next action:** Use the composition workbench (TASK-DK0188) instead of one-off fixtures for the next comparison; it reuses both approaches and checks source fidelity.
- **Superseded by:** TASK-DK0188 for tooling; this task's findings stand.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
