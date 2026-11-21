---
id: TASK-DK0444
title: "Generate isolated r10 bundles and measure bar"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-20"
updated: "2026-11-20"
---

## Goal

Generate isolated fresh r10 candidate bundles for both Looks and measure the bar and frame bounds, with reproducible provenance.

## Non-goals

Do not edit product code, use a browser, touch the database, or overwrite existing artifacts.

## Definition
- **Assumptions and readings:** Read root and backend instructions, current handoff, DK0426, DK0439 and DK0440. Generate the six agreed desk days and refetched live/fullstory auto, preview and full families; no screenshots.
- **Questions asked:** The owner explicitly requested r10 now and isolated non-overwriting output. Coordinate if the generator cannot target an isolated directory.
- **Beyond the ask:** Bind output to source and raw input hashes, expose failures and measure emitted geometry, not only placement.
- **Raw material:** Current dirty source, captured and measured corpus, style files, review generator and bar rig.
- **Method and tools:** Run isolated generation serially, monitor resources, hash source and input trees before and after, and measure bar and primitive bounds.
- **Independent proof:** Generator counts, separate bar and bounds tools, and input/source hash comparisons expose stale or incomplete artifacts. No visual quality claim is possible.
- **Rewritten ask:** Generate both Looks and requested families safely in new directories and report complete provenance, refusals, bar and bounds without screenshots.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** The owner receives current plans and honest numerical evidence for later visual review.
- **Plausible failure:** Concurrent edits or implicit measured inputs make the bundles stale or misattributed; counts can hide refusals or overflow.
- **Falsifier:** Compare source and input hashes before and after; enumerate requested families and per-frame pages/refusals; independently inspect emitted primitive bounds.

## Plan
1. Inspect safe output controls and record exact inputs and source hashes.
2. Generate serially in new isolated Look directories with resource monitoring.
3. Run the independent bar and bounds checks, record failures and provenance.

## Progress
- 2026-11-20: Task framed; read the handoff and corrected source-chrome evidence.

## Recall
### 2026-11-20T04:08:10+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Private isolated output: `harness-local/agent-workflow/evidence/r10-bundles-jTWH3i/`.
- `provenance.json`, `before.json`, `after.json`, `commands.txt`, resource and per-Look generation logs, summaries, bar reports and bounds reports.

## Claims
| claim | probe | result | not proved |
|---|---|---|---|
| Both Looks have fresh bundles for every requested family. | Private `paper-summary.json`, `daylight-summary.json`, generation exit files and `provenance.json` | Each has 26 bundles: 18 real, 8 fixtures; 282 A4 and 499 phone pages; zero frame refusals. | Rendering, image requests and visual quality. |
| Files bound by the manifest did not change between generation boundaries. | Compare `before.json` and `after.json` | All 362 listed source and input hashes match; HEAD e9bf68e990be6b0124e539322d0868b6530e3add with a dirty tree. | Runtime package state, unlisted sources, or changes reverted between snapshots. |
| The native bar fails contested and rhythm in both Looks. | `paper-bar-native.json` and `daylight-bar-native.json` | 32/32 clean; contested 23 versus 20; heavy rhythm .71/.43 and refetched live .17/.18 versus .60. | Browser layout, readability and editorial judgment. |
| Comparison to the earlier bar needs the same edition scope. | `paper-bar-historical.json` and `daylight-bar-historical.json` | Excluding preview and full comparison families: contested 20, rhythm still fails; 28/28 clean. | A claim that the changed native scope should be the product's permanent bar. |
| No emitted primitive rectangle crosses a frame edge in these bundles. | Private summaries plus `check_frame_bounds.py` on both directories | Four-edge check 0 violating pages across 1,562 pages; independent bottom-only check 0. | Glyphs, visual collision, or image loading. |

## Blockers
- The bar fails as stated. Full verification and visual inspection are outside this delegated task. Do not run the default database-using gate against user data.

## Terminal Status
- **Current state:** Generation and numerical measurements complete; task remains in progress pending a safe gate or parent review.
- **Next action:** Parent may use the private bundles for a separate browser shoot and resolve the bar failures. Confirm a safe gate before review-ready status.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
