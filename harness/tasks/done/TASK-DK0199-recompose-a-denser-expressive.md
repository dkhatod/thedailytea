---
id: TASK-DK0199
title: "Recompose a denser expressive edition"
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

Recompose the experimental fictional edition using the owner's preferred paper and art-direction studies: fuller pages, differentiated headlines, varied layouts, and subheadings kept with their following text. Preserve selected stories and their available bylines and decks, and inspect each whole page.

## Non-goals

Production composition, frozen page contracts, section-flow decisions, automated editorial judgments, and private content.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner wants the layouts and hierarchy of the liked examples, not a new aesthetic or one repeated columns template. Use more existing fictional stories where they make sense; do not fill gaps with decoration.
- **Questions asked:** The owner approved adding fictional stories and said to follow the examples they liked, including the paper-page design. The preceding proposal was a denser, varied edition with clear reading structure.
- **Beyond the ask:** An editor checks whole-sheet rhythm, story hierarchy, attribution and semantic breaks, not only whether body blocks fit. Preserve the original study as a comparison.
- **Raw material:** `docs/paper-page-design.md`, `docs/editorial-direction.md`, their referenced A1/A2 and direction 7 visual studies, the current full-page render and the fictional source corpus.
- **Method and tools:** Use the existing experimental renderer and source-coverage helper; write failing tests for heading breaks and source coverage, add source-backed story units, manually art-direct varied page regions, and inspect each complete page in Chrome.
- **Independent proof:** Node plan tests, browser coverage/overflow and headline/attribution checks, whole-sheet screenshots, and the owner's visual judgment. No test claims artistic quality or universal pagination.
- **Rewritten ask:** Build a denser but expressive complete experimental newspaper grounded in the liked examples, with varied readable page structures, editorial hierarchy, and no stranded subheadings or fabricated content.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Examine both approved references and the existing fictional material; preserve the current study for comparison.
2. Add failing plan checks for source coverage and subheading breaks; recompose the experimental pages using authored source ranges, visible attribution and variable hierarchy.
3. Run tests and inspect each full page, both image treatments, continuation links and narrow-screen behavior; record limits before owner review.

## Progress
- 2026-11-08: Owner identified excessive unartistic whitespace, competing equally sized headlines and a subheading stranded at the end of a page. Owner approved using additional fictional stories and asked to follow the liked paper-page examples.
- Reviewed `newspaper-front-page.html` and the preferred direction 7. Replanned all twelve fictional items as three sheets instead of leaving five items spread over four. Kept the previous built edition separately at port 8800 for comparison; the revised build uses port 8801.
- The first three-page plan overflowed; moving complete briefs and a continuation, not clipping, resolved the measured errors. Available decks and bylines print, and continuation links focus the correct story part. A source subheading and its following block now stay on the same page and browser column.

## Recall
### 2026-11-08T15:32:34+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `scripts/editorial_experiment/complete/`
- `docs/complete-edition-experiment-design.md`
- Revised local preview: `http://127.0.0.1:8801/`; earlier built version: `http://127.0.0.1:8800/`.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: criterion_met
  criterion: Selected source blocks appear exactly once in story order, with no stranded subheading.
  evidence: The plan tests use the entire fictional corpus; browser diagnostics report 38 blocks, zero coverage errors, no observed region overflow and no heading-column failure for both image variants.
- kind: criterion_met
  criterion: Story continuations lead to their actual next parts.
  evidence: Browser clicks reached `part-front-lead-2` and `part-gallery-3` with focus.
- kind: criterion_met
  criterion: Available fictional bylines are shown.
  evidence: Browser inspection found all five source bylines. Decks are printed at story openings.

## Blockers
- none

## Terminal Status
- **Current state:** Revised experimental edition ready for owner visual judgment, subject to gate verification.
- **Next action:** Review the complete sheets with the owner; do not generalize the hand-authored layout to production.
- **PR:** None.
- **Merge commit:** None.

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
