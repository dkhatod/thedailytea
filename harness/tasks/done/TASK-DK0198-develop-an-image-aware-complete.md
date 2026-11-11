---
id: TASK-DK0198
title: "Develop an image-aware complete edition"
owner: "Dhruv Khatod"
branch: ""
base: "b095e65dc1cc3bc6e99b437958ef677f5a590130"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-11"
---

## Goal

Create and inspect a complete experimental edition that carries direction 1's accessible image-and-headline composition into varied multi-story interiors. Compare atmospheric and information-bearing image treatments and allow unobstructed inspection.

## Non-goals

Production composition, reader, persisted edition contracts, automated semantic image understanding, and committed private content.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Build one complete newspaper-like edition, not a postcard or a fixed two-column template. The preferred first opening balances image and reading; the third's spatial energy must continue through interiors.
- **Questions asked:** The owner liked directions 1 and 2, warned against obscuring an important image, and said direction 3's expressive header demands equally intentional interiors. The owner approved developing one edition and testing image visibility.
- **Beyond the ask:** Make the relationship between an image, headline and reading path explicit across the edition, and show uncertainty about what an image contains instead of pretending to infer importance.
- **Raw material:** Owner feedback, the measured edition studies, selected fictional source blocks, licensed illustrative imagery, and a source-grounded information-bearing graphic.
- **Method and tools:** Produce an independently rendered measured edition with several distinct multi-story page structures, unobstructed image viewing and image-format comparisons; inspect the complete flow in the browser.
- **Independent proof:** Source coverage and page-fit checks, browser tests of the image viewer and alternate image aspect, image-credit checks, and owner visual judgment.
- **Rewritten ask:** Develop a visually coherent, varied experimental edition around the inviting first direction while preserving full image visibility and representing actual source information accurately.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Record the approved creative brief and define the page and image comparisons.
2. Build and inspect an experimental edition with varied multi-story layouts and safe image inspection.
3. Verify source coverage, fit and image-viewer behavior; record limitations and invite visual review.

## Progress
- 2026-11-08: The owner approved developing a complete edition with direction 1 as the main reference, direction 2's title emphasis, and direction 3's spatial energy across the interiors.
- Built four different multi-story page arrangements from the same five selected fictional stories. A cover comparison swaps a credited illustrative photograph with a portrait information graphic; both are experimental substitutions for the fictional source image. A full-image dialog shows either complete asset and its credit or provenance.
- Added a manually drawn survey figure and a timeline grounded in the fictional source. Browser checks report all 24 selected body blocks in order and no observed region overflow for either image choice. On a 390px viewport pages require horizontal panning. No semantic image understanding or automatic editorial decisions are claimed.

## Recall
### 2026-11-08T08:34:11+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/complete-edition-experiment-design.md`
- `scripts/editorial_experiment/complete/`
- Local fictional preview: `http://127.0.0.1:8800/`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: node --test scripts/editorial_experiment/model.test.mjs scripts/editorial_experiment/studies/plan.test.mjs scripts/editorial_experiment/complete/plan.test.mjs
  result: pass (9 tests)
- kind: criterion_met
  criterion: Both image variants preserve the selected source blocks and have a clear complete-image view.
  evidence: Browser checks report four pages, 24 blocks, zero coverage errors and zero observed overflow for both variants; the portrait graphic uses contain. The dialog opened with correct provenance and returned focus to its trigger on close.
- kind: criterion_met
  criterion: The lead story has a continuation path.
  evidence: Browser click on the opening's continuation link reached page 2 and focused its page.

## Blockers
- none

## Terminal Status
- **Current state:** Prototype built and ready for owner visual review; production generalization remains out of scope.
- **Next action:** Collect feedback on interior layout, image comparison and visual rhythm before proposing a production bridge.
- **PR:** None.
- **Merge commit:** None.

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
