---
id: TASK-DK0541
title: "Explore expressive picture composition"
owner: "Dhruv Khatod"
branch: ""
base: "b1817f78115883273442871ffd0460df9557d3bc"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-03"
updated: "2026-12-03"
---

## Goal
Build an HTML art-direction study for a magazine-like News experience using real edition material. Compare visual directions for desktop and mobile.

## Non-goals
Do not change production behavior or claim an unbuilt concept works in the reader.

## Definition
- **Assumptions and readings:** The owner wants expressive News desks, openings, and reading pages. Reuse across other desks is useful but not the goal. Read the composition engine, decision, gaps, art direction, and drawing vocabulary documents.
- **Questions asked:** The owner chose real current editions, references researched by the contributor, rendered comparisons on desktop and mobile, and engine-led editorial judgment. They welcome one- and two-column layouts and experimental imagery; present a spectrum of trust safeguards. They approved HTML exploration before rebuilding a selected form in the engine.
- **Beyond the ask:** Make the selection of scale, page shape, and visual intensity explainable and responsive to material, not a rotation of effects.
- **Raw material:** Real News stories and image assets in available editions; current code and style data; primary visual references.
- **Method and tools:** Study real material and references, sketch diverse options, compare renderings, and map decisions to existing contracts and missing capabilities.
- **Independent proof:** Inspect concepts at reading size on both viewports and compare them with reference work; verify source-image and article provenance. A concept is not production proof.
- **Rewritten ask:** Explore an expressive, legible magazine-like News paper that chooses its composition for each story and explains its choices, with real-story visual comparisons and reusable foundations.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan
1. Inspect composition direction, real content, and visual references.
2. Develop and render candidate visual directions.
3. Review the concepts and document their selection and implementation boundaries.

## Progress
- 2026-12-03: Read current composition direction, image decisions, gaps, art direction, and drawing vocabulary. The owner approved HTML-first visual studies, followed by a real engine proof of a selected form.
- 2026-12-03: Found a local corpus with 355 article records that state picture URLs. Picture availability and rights still require a check per selected story.
- 2026-12-03: Compared the existing News Board A reading reference and the local cinematic, gallery, full-bleed, and headline/portrait studies. Snow Fall's makers describe pacing images as part of a single edited narrative (https://source.opennews.org/articles/how-we-made-snow-fall/).
- 2026-12-03: The owner preferred Lift without its giant numeral, a smaller Evidence Plate title, Departures without the oversized quote, and The Hearing without another quote. They found Rendering as Object weak. Revised the study and folded the weak direction for reference.

## Recall
### 2026-12-03T16:32:26+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/news-picture-composition.html`: five real-story editorial concepts, desktop/mobile study controls, and a preliminary engine gap ledger.
- `/tmp/dailytea-c2-desktop.png` and `/tmp/dailytea-c1-mobile-final.png`: local browser captures; temporary and not committed.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The study uses five real-story concepts. | `docs/mockups/news-picture-composition.html` -> sections c1–c5 | Five named concepts and source details | Does not prove the engine generates them. |
| The revised study fits a 390 px browser viewport. | `agent-browser` browser evaluation of `document.documentElement.scrollWidth` | 390 px at a 390 px viewport; 1440 px at 1440 px | Does not prove every device, image, or content variant fits. |
| The reviewed distractions were removed. | Local text assertions on concepts 1, 3, and 4 | Four checks passed; three failed before the edit | Does not prove reading comfort or contrast by itself. |
| Baseline documentation verification passed. | `make verify-docs` | 169 harness tests passed; seam and scrub passed | This ran before the final prototype revision and is not a final gate. |
| Baseline fast verification is red. | `make verify-fast` | Five Ruff findings in existing tracked backend files | No later fast checks ran. |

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
- `make verify-fast` stops on five Ruff findings in backend files outside this study. Do not modify those files without alignment.
- The source satellite image is large and was still loading in the independent browser check; the prototype relies on publisher-hosted images.
- This is an art-direction study, not proof of engine rendering or a finished article-flow system.

## Terminal Status
- **Current state:** IN_PROGRESS; visual study ready for owner direction, gate blocked by baseline Ruff failures.
- **Next action:** Review the concepts, choose the direction and extend it into an article sequence; then build and prove the chosen mechanism through the engine.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
