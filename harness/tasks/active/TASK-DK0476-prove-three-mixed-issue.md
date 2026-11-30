---
id: TASK-DK0476
title: "Prove three mixed issue art directions"
owner: "Dhruv Khatod"
branch: ""
base: "7bef625d1adabeea6b036030551169d6f0cf8bb7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-25"
updated: "2026-11-25"
---

## Goal
Compare three whole-issue flatplans and two reading-size finalists. Identify which choices the current engine can express and which need a narrow extension.

## Non-goals
Do not change product code, alter configured desk order, create a setting, or advance Back3.

## Definition
- **Assumptions and readings:** The owner approved the local workbench, not a live form. Treat extensibility as a claim to test.
- **Questions asked:** The prior review held production. The owner approved the three-direction workbench and asked for modular extension.
- **Beyond the ask:** Compare editorial sequences on the same sources. Show an issue that works when a pairing or picture fails.
- **Raw material:** Use the saved issue corpus, mixed.html, the flatplan wall, and landed engine contracts.
- **Method and tools:** Freeze the source ledger, sketch three flatplans, then set two finalists at reading size.
- **Independent proof:** A reader who made neither board reports reading order. A separate contract trace checks what the engine represents.
- **Rewritten ask:** Prove a variable, native-media reading experience without requiring bespoke code per issue.

## Budget
Use bounded local work. No heavy compose while the disk guard blocks it.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** The owner compares complete issues. Implementers get a map of existing owners and missing capabilities.
- **Plausible failure:** A polished specimen depends on copied source text, hand positions, or a made-up relation.
- **Falsifier:** Cold read the finalists and trace selections, fit, and destinations against actual contracts. Try held-out refusal cases.

## Plan
1. Freeze a source ledger and compare three thumbnail flatplans.
2. Bring two finalists to A4 and phone. Trace the required capabilities to landed contracts.
3. Run an independent read and a held-out check. Record the owner's verdict before a production brief.

## Progress
- 2026-11-25: Owner approved local workbench. Back3 remains held. No production change authorized.
- 2026-11-25: Started MixedWall and MixedSeam in separate Hy4 lanes. Heavy jobs remain blocked by the disk guard.

## Recall
### 2026-11-25T16:50:25+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX

## Artifacts
- `harness-local/agent-workflow/r11-mixed-source-build-plan.md`

- `harness-local/review/shots/mixed-workbench/engine/trace.md`
- `harness-local/review/shots/mixed-workbench/engine/boundaries.md`

## Claims
| claim | probe | result | not proved |
|---|---|---|---|
| Workbench has separate art and contract owners. | Agent dispatch receipts and manager handoff §35 | Both agents started. | No source ledger, visual result, or engine capability proved yet. |
| Existing forms cover part of the art workbench. | MixedSeam source trace against `7bef625d` | Depth, cover/index ingredients and album/episode forms found; exact anchor, sole linked index and media facts need separate checks. | No runtime test, visual result or approval of contract changes. |

| Three controlled issue routes are available. | `.venv/bin/python harness-local/review/shots/mixed-workbench/wall/verify_ledger.py` | PASS: 11 roles, 33 whole paragraphs, three 8-page routes. | Reading-size art, live actions, and native Spotify not proved. |

## Blockers
- Production edits await owner art review, queue gates, and seam checks.

## Terminal Status
- **Current state:** Local workbench approved; proof pending.
- **Next action:** Freeze the ledger and compare flatplans.
- **PR:** None.
- **Merge commit:** None.
