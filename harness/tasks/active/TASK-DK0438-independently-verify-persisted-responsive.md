---
id: TASK-DK0438
title: "Independently verify persisted responsive reader"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-19"
updated: "2026-11-19"
---

## Goal
Verify responsive reading against a real, isolated production stack and scoped stored plans.
## Non-goals
Do not alter product code or existing data and services.
## Definition
- **Assumptions and readings:** Read root, frontend, backend, ambition, evidence, ponytail, browser and Svelte guidance. The dirty worktree is the requested revision; record its snapshot.
- **Questions asked:** None needed; the requested isolation and path are specific.
- **Beyond the ask:** Distinguish composed plans from synthetic fixtures and report all unproved cases.
- **Raw material:** Current code, composition service, realistic source documents, persisted plans and browser requests.
- **Method and tools:** Use a disposable Postgres cluster, isolated build, real services and focused Chromium smoke.
- **Independent proof:** Inspect scoped database rows, real HTTP responses and visible browser content.
- **Rewritten ask:** Test responsive reading and printing through actual production persistence without touching existing resources.
## Budget
- Focus on the requested browser smoke; do not run a full suite.
## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
## Evidence plan
- **Consumer and outcome:** Readers receive the correct persisted frame and print A4.
- **Plausible failure:** A fake API or copied fixture can conceal an integration failure.
- **Falsifier:** Observe production requests, schema versions, visible frame, and another user's 404.
## Plan
1. Snapshot source and provision private services.
2. Compose real plans and run focused browser checks.
3. Record limitations and clean only owned resources.
## Progress
- 2026-11-19: The agent ran the isolated real-stack smoke and saved its logs and scripts. Its session ended at a usage limit before its final report. The parent verified the recorded smoke and PDF summaries, then stopped only the task-owned socket-only Postgres cluster; temporary data remains.
- 2026-11-20: Restarted the same task-owned cluster and used its still-running task-owned services and isolated build for additional headless Chromium probes. Six probes passed and one failed: curated headlines were not reachable with Tab. The snapshot manifest still verifies; it is not a final-revision run. An initial probe failed because its setup clicked a covered body; the corrected probe used the keyboard directly.

## Recall
### 2026-11-19T23:08:09+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/agent-workflow/evidence/dk0438/` (private scripts, smoke log, PDF measurements, PDF and snapshot manifest).
- `continuity.mjs`, `continuity.log`, `open-article-pdf.log` in that directory; the open-article PDF is retained inside the task-owned temporary directory. Snapshot manifest SHA-256: `6256448a3faa4914c4d11009162c86c30562516e34cdc40083b76b3cf9a7d6ff`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Composed v2 phone and A4 frames render through the persisted reader path; fallback and scoped reads work. | `harness-local/agent-workflow/evidence/dk0438/smoke.log` | Eight recorded PASS cases cover phone, A4, missing phone, historical v1 fallback, same-frame reload, ambiguous resize, a delayed response, and another user's 404. | The agent ended before its final report. Open-article, zoom, keyboard accessibility and actual reader interaction beyond these cases were not established by this log. |
| The captured phone-reader print PDF uses A4-sized pages. | `harness-local/agent-workflow/evidence/dk0438/pdf.log` | Four pages measured about 595 × 842 points. | This sample does not cover a late print plan. |
| A phone reader with an open article gets A4 print output. | `continuity.log`, `open-article-pdf.log` | The article surface is hidden under print media; four print sheets and four PDF pages measure 594.96 × 841.92 pt. | No physical printer or visual inspection; one edition and captured snapshot only. |
| Recovery controls can be operated by keyboard in sampled failures. | `continuity.log` | Tab and Enter activate missing-phone retry, forced A4 503 retry, and ambiguous-resize switch; A4 retry loads the real plan. With article open and A4 unavailable, the print output displays the unavailable message. | No screen-reader announcement, focus restoration, other browsers or late print response established. |
| Zoom preserves place in a same-frame resize. | `continuity.log` | Zoom changed the camera transform; resizing 390 to 500 CSS px kept the displayed P3/P4 selection. | Not browser page zoom, cross-frame continuity, or persisted zoom. |
| Curated headlines are reachable to keyboard readers. | `continuity.log`; `Primitive.svelte`, `input.ts` | FAIL: 55 Tab presses did not reach a curated article headline. Rendered H3 has no tabindex; keyboard opening requires headline focus. | This is one edition and Chromium, not a screen-reader audit. No repair made. |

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
- The sampled curated article headline is not Tab reachable; a product repair and independent retest are needed.
- Full verification and final-revision browser evidence remain open. The captured snapshot predates current edits; no screen-reader or physical-print testing was done.

## Terminal Status
- **Current state:** Isolated browser probes recorded, with a keyboard accessibility failure. The socket-only task Postgres and task-owned API PID 64285 and frontend PID 64238 were stopped after ownership checks. The private snapshot, database and PDF remain under `/tmp/tdt-dk0438-Ug6C8qyF`; no user resources were removed.
- **Next action:** Repair and independently retest keyboard article access, then rerun relevant browser probes on the final revision.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
