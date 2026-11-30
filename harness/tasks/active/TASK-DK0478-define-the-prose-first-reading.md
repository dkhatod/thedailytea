---
id: TASK-DK0478
title: "Define the prose-first reading depth proof"
owner: "Dhruv Khatod"
branch: ""
base: "b1553e688ee5b600be2c8c97c54e00f10eaaaf39"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-26"
updated: "2026-11-26"
---

## Goal

Define an edition proof that spends extra reading time on deeper source prose before adding more features. Show how a reader resumes at the next unread passage without repeating or skipping prose.

## Non-goals

Do not change production code, settings, desk order, shapes, or the reserved continuation contract. Do not declare a static board to be browser or production proof.

## Definition
- **Assumptions and readings:** Keep one primary home per item. Use an image with its own story where the prose gives it context. Refuse an image that does not earn space.
- **Questions asked:** The owner chose deeper reads before more features. The owner chose a substantial in-paper cut and exact resume when the story does not fit.
- **Beyond the ask:** Compare the same issue at two supported lengths. Keep the order and typography constant so the reader can see where the extra minutes go.
- **Raw material:** Use the saved Issue v2 source blocks, the clean FAA prefix in Issue v2 News, the Watching sibling, R11 captures, and a held-out no-picture issue.
- **Method and tools:** Make a flatplan and a block ledger, then compare A4 and phone at reading size. Trace what the length setting controls and how the frozen edition binds article identity.
- **Independent proof:** Compare emitted blocks and minutes against the saved source. Detect an unrelated image, a wrong-version anchor, an omitted paragraph, and extra rows in place of deeper prose.
- **Rewritten ask:** Make News read like a magazine. Spend extra time on the chosen stories first. Keep short listings in More. Show how the exact next unread passage remains reachable.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** A reader gets more continuous source prose at the longer length, without losing desk order or reading place.
- **Plausible failure:** An image can sit next to the wrong story, or a longer edition can add teasers and resume the wrong version.
- **Falsifier:** Check block identity, order, omissions, and first unread anchor against saved material. The no-picture day must pass without filler.

## Plan
1. Trace the supported length controls and the existing pinned-reader boundary.
2. Specify the matched short/long board and held-out case. Keep the continuation proposal separate.
3. Draft a local A4 and phone board from Issue v2 with News and one distinct Watching turn. Use the same saved prose, desk order, and article-depth policy across both lengths. Keep the board separate from the engine.
4. Check the board against the saved block ledger. Refuse unrelated images and false minutes. Show the intended continuation passage without claiming the Reader can resume there.
5. Open the matched pages for owner review before any production change.

## Progress
- 2026-11-26: Owner chose depth before breadth, story-owned imagery, and exact continuation for a cut article.
- 2026-11-26: Added the depth and image association rule to the page kit. The docs gate passed. The matched reading proof remains open.
- 2026-11-26: Vary sitting time for the primary proof. Hold article mode fixed. Hold the cast and order fixed on the board to isolate depth. The current engine need not produce that board unchanged. Treat the preview/full comparison at fixed time as a separate diagnostic.
- 2026-11-26: Use News and Watching for the first matched board. Keep BBC in Watching. The owner wants a bold, immersive full-page album treatment in digital, without a boxed sleeve. Treat a compact print treatment as a later design problem. Keep album work out of this proof.

- 2026-11-26: The local board checker passed 26 frames and rejected four negative controls. Opened the matched A4 starts for owner review. Deferred automated visual capture because swap was about 10.5 GiB.

- 2026-11-26: Owner accepted the continuation. Do not repeat a display title on consecutive continuation pages. Use the existing Reader action for the opening article title and its gold cue. Do not add a mock link.
- 2026-11-26: Owner approved the staged roadmap. Started read-only composition, Reader and release preflight on `b1553e68`, with one Hy4 watcher. Keep production edits on hold until the briefs establish path ownership, acceptance and seam requirements.
- 2026-11-26: Owner waived the swap hold. One guarded offline Chromium fit probe measured all 26 frames. The two shared A4 leaves clip prose and overlap the folio. Three long phone frames clip prose. This is a mockup fit failure, not a runtime failure.
- 2026-11-26: Preflight separated the clean integration tip, the five-path Reader candidate, test-oracle patches, and Back3. Freeze Reader independently at `b1553e68`. Start one bounded real-day composition baseline. Do not treat an order-only flow correction as a substitute for proving sustained News prose.

- 2026-11-26: Exact-base station generation composed five real days on A4 and phone, with zero refusals. Strict static fit passed eight frames and reported two empty-cell faults. The evidenced order defect is separate from depth. The same engine prints openings from 124 words to full text on different inputs; these are not matched comparisons. Started exact pinned-Reader browser comparison on its separate five-path candidate.

- 2026-11-26: The owner chose to repair existing preview behavior first. The separate production slice must keep the current article mode and desk order. The 213-word A4 and 124-word phone results are predictions, not acceptance thresholds or proof of sustained reading. Keep exact resume and the separate desk-order defect out of that slice. See the `NewsOpeningDesign-20261126T1922Z` draft in the local manager inbox.

## Recall
### 2026-11-26T17:26:52+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/curated-edition-page-kit.md` §1 (editorial rule)
- `harness-local/agent-workflow/curated-paper-roadmap.md` (manager's staged plan, not production approval)
- `harness-local/review/shots/mixed-workbench/issue-v2-watching/index.html` (visual precedent)
- `harness-local/review/shots/mixed-workbench/issue-v2-news/PROOF.md` (source continuity precedent)
- `harness-local/review/shots/mixed-workbench/reading-depth/index.html` and `PROOF.md` (local matched board and evidence)
- `harness-local/agent-workflow/evidence/reading-depth-render/geometry.json` and `run.log` (offline Chromium fit)
- `harness-local/agent-workflow/evidence/paper-real-route-base/README.md` and `results.json` (real engine baseline at exact base)

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The owner chose depth before breadth and exact continuation. | Owner answers in this session | Direction confirmed | No board, protocol, or product behavior proved |
| The page kit records the editorial rule. | `git diff --check -- docs/curated-edition-page-kit.md` and `make verify-docs` | Diff clean; seam gate and scrub passed; 112 tests passed | Does not verify the product or resume contract |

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

| The longer local board prints 480 additional saved FAA words before Nvidia and Watching. | `reading-depth/verify.py --self-test`, reported by MatchedIssueBoard and linked in `PROOF.md` | 26 frames, 90 source paragraphs, eight images; all four negative controls rejected | No rendered fit, current engine behavior, or Reader resume proved |

## Blockers
- Production continuation work awaits seam review.

## Terminal Status
- **Current state:** Local board checked against the saved source. Owner accepted the continuation with a lighter title treatment.
- **Next action:** Preflight the production reading slice. Require geometry and folio checks to reject the observed clip failures.
- **PR:** None.
- **Merge commit:** None.

## Verification

`make verify-docs` passed for the page-kit amendment. The matched editorial proof still needs independent review.
