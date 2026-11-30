---
id: TASK-DK0479
title: "Repair News preview at an in-source image"
owner: "Dhruv Khatod"
branch: ""
base: "b1553e688ee5b600be2c8c97c54e00f10eaaaf39"
status: IN_PROGRESS
subproject: "composition"
depends_on: []
created: "2026-11-26"
updated: "2026-11-26"
---

## Goal

Let a News preview reach eligible prose after a source-owned image when that image and prose fit in order. Use one editorial paragraph cap. Apply frame fit only to shorten the legal excerpt.

## Non-goals

Do not change article modes, desk order, settings, exact resume, or non-Story forms. Do not mark the sustained-reading milestone complete from this repair.

## Definition

- **Assumptions and readings:** A preview still previews. An image can sit inside an uninterrupted source prefix but cannot authorize a jump over prose. Keep the existing fallback when a longer legal excerpt does not fit.
- **Questions asked:** The owner chose to repair preview first rather than require sustained openings on both screens in the first change.
- **Beyond the ask:** Check what the reader gets after layout, not only what the editor requests. Prevent the budget, emitted blocks, and settled minutes from disagreeing.
- **Raw material:** Use the exact measured baseline corpus, ordered saved blocks, break scores, style cap, and rendered route. The crowded example is 69 words, 55 words, an image, 89 words, then 39 words.
- **Method and tools:** Trace callers. Compare the clean base and candidate with one corpus, preset, mode and desk order. Test supported A4 and phone frames. Compare a source-block ledger and browser geometry with emitted content.
- **Independent proof:** A consumer regression fails on the legitimate A4 excerpt on the base. The candidate preserves source order and credit and passes a deliberately unfittable case by choosing a shorter excerpt. A reviewer who did not build the change checks the generated route at reading size.
- **Rewritten ask:** Repair preview so a fitting in-source picture does not end a News opening by accident. Show the legal prefix, cap, and printed minutes from source to emission. Check the quiet and constrained cases before claiming success.

## Budget

Use an isolated worktree. Run executable checks in one guarded slot. Stop on a guard kill or harness setup blocker and report the exact command.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The reader gets a longer truthful News excerpt when it fits, or a shorter truthful excerpt when it does not.
- **Plausible failure:** In-place image support turns into a prose skip; one fit path raises the cap; settled minutes count blocks that the page did not emit; phone clips or overlaps the folio.
- **Falsifier:** Check emitted block identity and order against a saved prefix. Cover a correctly owned image, an ownership mismatch, a quote or list boundary, and a tighter frame. Check same-input A4 and phone output for fit and reported minutes. Check a quiet day without inventing another story.

## Plan

1. Draft a narrow gated ADR. Establish whether the cap and cut can share an existing helper, and whether tie-breaking can stay local to News preview rather than alter all break scoring. Write a failing consumer test before changing code.
2. Repair only the demonstrated behavior. A style cap, a legal prefix and a safe frame cut must agree. Use equal-score later cuts only where the regression demonstrates the need, and never past the cap.
3. Record same-input base and candidate outputs, including changed page counts and minutes. Inspect a generated real-route render on A4 and phone. Gate the final scoped diff and hand it to human review.

## Progress

- 2026-11-26: Owner selected the small repair. The agent predicted 213 words on A4 and 124 words on phone. These are hypotheses, not measured candidate output or release thresholds.

- 2026-11-27: Owner paused new composition work to address verification latency. Resume after the verification audit selects a coverage-preserving trial and the manager confirms sequencing. No preview implementation started.

## Recall
### 2026-11-26T19:24:55+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX

## Artifacts

- `harness-local/inbox/oaknova.md`: marker `NewsOpeningDesign-20261126T1922Z`.
- `harness-local/agent-workflow/evidence/paper-real-route-base/results.json`: exact base and measured input identity.

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| The crowded baseline preview stopped at 124 words. | `harness-local/agent-workflow/evidence/paper-real-route-base/results.json` and exact facts probe in `NewsOpeningDesign-20261126T1922Z` | Its first two prose blocks total 124 words; a source-owned image precedes later legal breaks. | Candidate excerpt length, geometry and reader benefit. |

## Blockers

- No production patch yet. Draft the gated ADR and review test scope before code.

## Terminal Status

- **Current state:** Definition recorded. No candidate, no implementation evidence.
- **Next action:** Recall, gated design draft, then a failing consumer test.
- **PR:** None.
- **Merge commit:** None.

## Verification

Planned: narrow regression, guarded matched composition and real-route geometry, then `make verify-fast` on the final backend diff. Use the full gate if the diff triggers it.
