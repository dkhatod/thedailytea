---
id: TASK-DK0540
title: "Diagnose missing article image in generated paper"
owner: "Dhruv Khatod"
branch: ""
base: "fc797cc58a77c8cb200ace0a10f50d472166ac9f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-03"
updated: "2026-12-03"
---

## Goal

Identify why the pictured article image fails in the generated edition and fix the general cause, with reader-level proof.

## Non-goals

Do not weaken picture ownership or user scoping, change source material, or hide failures with a cosmetic placeholder.

## Definition
- **Assumptions and readings:** The screenshot shows a failed image in the newly generated local account's paper; the exact item and request remain to be verified.
- **Questions asked:** None yet: the owner supplied the screenshot and requested diagnosis and a general fix.
- **Beyond the ask:** Trace source, frozen plan, authorized image proxy and real browser; distinguish missing data from delivery failures and test another consumer.
- **Raw material:** The screenshot, signed-in edition, image network responses, stored item versions, picture contracts and relevant prior ADRs.
- **Method and tools:** Reproduce in an isolated browser session and use user-scoped queries; write a falsifier before the smallest fix.
- **Independent proof:** The original image loads in the real reader and a regression proves correct ownership and delivery without leaking another user's picture.
- **Rewritten ask:** Identify and repair the general picture-delivery failure so real articles render their images securely and failures remain explainable.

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
1. Identify the exact failed reader image and trace its source and proxy.
2. Add a failing regression and correct the narrowest cause.
3. Verify the original edition in a real reader and run focused tests.

## Progress
- 2026-12-03: Page 5 requested a resized body image and the proxy returned 404. The body stored the original image, but the rendition scope enumerated only lead and gallery pictures.
- 2026-12-03: The scoped body-image regression failed first. The fix includes typed image blocks and their stated best forms in picture-route scope, without changing cut-out scope. Proposed ADR-0133 records the decision.
- 2026-12-03: Reloaded the same frozen edition after restarting the local API: the exact request returned 200, the rendered image had natural size 430 by 571, and the reader showed no missing-picture placeholders. The database-backed API test also proves another user receives 404.
- 2026-12-03: The owner reported page-flipping flashes and image visibility changes while scrolling. A headless video of navigation after the fix did not reproduce a flash. Asked for a post-reload observation and reader mode; this remains open, not claimed fixed.

## Recall
### 2026-12-03T16:08:09+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-12-03T16:09:44+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| <one sentence a reader would recognise> | `<exact command>` or `path/to/artifact.json` -> `<field>` | <the number or the pass count> | <what this does not cover> |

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
- The reported navigation flash is not yet reproduced; waiting for the owner’s post-reload observation and reader mode. The full gate was previously deferred by the owner.

## Terminal Status
- **Current state:** Missing picture fixed and verified in the real reader; navigation flash remains under investigation.
- **Next action:** Reproduce the flash with the owner’s mode and post-reload observation; run the deferred gate when requested.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
