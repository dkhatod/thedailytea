---
id: TASK-DK0474
title: "Review Reader1 as an edited magazine"
owner: "Dhruv Khatod"
branch: ""
base: "66ae8886adb58db88af3184a33ea7e1cb3f037d6"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-25"
updated: "2026-11-25"
---

## Goal
Review both captured editions and propose an editorial sequence worth building.

## Non-goals
Do not change the reader, composition engine, or production data. Do not diagnose from mismatched renders.

## Definition
- **Assumptions and readings:** The gallery is a historical reader specimen. The owner asks for a visual review now, not a code change.
- **Questions asked:** No input blocks the review. Ask for design choices only after showing the evidence.
- **Beyond the ask:** Judge the sequence as a magazine editor would, then name a repeatable acceptance check.
- **Raw material:** The gallery screenshots, both days, both frames, and the handoff and current editorial decisions.
- **Method and tools:** Inspect screenshots, compare cover-to-content sequences, and sample print and viewer modes.
- **Independent proof:** Ask Hy4 to critique the captures independently. Require a matched-plan comparison before attributing drift.
- **Rewritten ask:** Identify what readers meet, read and remember. Name the few composition rules that make the strongest version repeatable.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The owner needs concrete decisions for the next board.
- **Plausible failure:** A different plan can look like renderer drift. A gallery can look strong while the reading sequence feels flat.
- **Falsifier:** Compare two real days and frames. Use independent critique and keep a good text-only case.

## Plan
1. Read the handoff and map the captures.
2. Inspect and compare the real edition sequence.
3. Record priorities and review criteria.

## Progress
- 2026-11-25: Opened visual review; delegated independent critique.

## Recall
### 2026-11-25T15:07:07+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/review/shots/reader1/index.html` — specimen gallery.
- `harness-local/agent-workflow/reviews/reader1-editorial-review.md` — evidence and build recommendations.
- `harness-local/agent-workflow/evidence/ad/ad-reader1-r2.md` — prior independent review of composed contents air.

## Claims
| claim | probe | result | not proved |
|---|---|---|---|
| The cover and contents repeat desk navigation. | `harness-local/review/shots/reader1/day{1,2}/desktop-newspaper.png` | Both covers list the three desks. Both contents pages show destination rows and then a second three-desk ledger. The same p2 structure appears across the sampled Day 2 phone modes. | Whether the current engine plan has the same structure. |
| The two News openers support different reading experiences. | `harness-local/review/shots/reader1/day{1,2}/desktop-newspaper-second.png` | Day 1 montage gives way to listings; Day 2 feature gives way to continuous prose. | Whether a proposed short-read form fits or its continuation works. |

## Blockers
- None for the capture review. Fresh independent Hy4 pass was requested; existing AD r2 independently identified the contents air.

## Terminal Status
- **Current state:** Historical captures reviewed. No product code or data changed.
- **Next action:** Compare the proposed sequences on the same corpus before implementation.
- **PR:** None.
- **Merge commit:** None.

## Verification
- Evidence: inspect original screenshot pairs and same-page phone modes; open the specimen index.
- Gate: `uv run harness/bin/harness.py task update TASK-DK0474 --status READY_FOR_REVIEW --docs-only` (`make verify-docs`).
