---
id: TASK-DK0442
title: "Define curated-only composition cutover"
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

Define the curated-only cutover in a draft ADR that names the superseded compatibility promise, protected data, implementation boundaries, and evidence required before deletion.

## Non-goals

Do not change production code, delete data, mark the ADR accepted, or invent unapproved reader-visible settings.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Read TASK-DK0434, ADR-0088 amendment 07, ADR-0089, project instructions and ambition, ponytail and evidence skills. The owner wants a curated-only product, not legacy compatibility.
- **Questions asked:** The owner chose inert historical edition records and untouched backups, a curated-native settings replacement, and an unsaved current-material preview. The initial two-preset proposal is not an approved first-cut interface: the owner asked us to inspect existing richer mockups and said additional presets are a later nice-to-have.
- **Beyond the ask:** Remove dead product paths without removing shared new-engine guarantees or turning an unsupported historical record into silent data loss.
- **Raw material:** Existing dispatch, migrations, settings, reader and API consumers, accepted ADRs, owner answers and task investigation.
- **Method and tools:** Draft an explicit superseding ADR with product and data boundaries, staged cutover, seam requirements, and measurable consumer-level gates. Align reader-visible controls separately.
- **Independent proof:** Review the proposed decision against source consumers and owner choices. Subsequent implementation must prove real scheduled/manual composition, preview, persistence, scoping, reader and print.
- **Rewritten ask:** Make curated the sole engine, remove old engine and v1 readers, retain old records and backups inert, and define safe cutover evidence before implementation.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The owner and implementers need an unambiguous cutover contract.
- **Plausible failure:** A draft permits deleting historical data, retains an old-engine preview, or claims unsupported settings behavior.
- **Falsifier:** Trace the decision against owner answers, current dispatch and preview callers, and the existing ADRs; check that required evidence covers the real consumer.

## Plan
1. Confirm owner choices and source consumers.
2. Draft a superseding decision with explicit data boundaries and open settings design.
3. Ask for human review and acceptance before implementation; run the proportionate documentation checks.

## Progress
- 2026-11-22 (OakNova, from TASK-DK0461): at the cutover, `test_generate_now_db` placement assertions move to curated page plans. No composer selector in tests.
- 2026-11-20: Owner chose curated-only composition, inert legacy and curated-v1 records with backups untouched, and an unsaved preview of current material and reading history. The owner accepted the cutover ADR direction but then asked us to inspect richer settings mockups; initial two-preset wording was withdrawn pending alignment. The owner endorsed settings v5 and its Look gallery as visual direction, while deferring section and other advanced customization. Independent review identified historical payload protection, full v2 validation and migration/reader proof gaps; revised the draft. Detailed settings, preview and unsupported-edition behavior remain open.

## Recall
### 2026-11-20T03:30:34+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness/tasks/active/TASK-DK0434-plan-retirement-of-legacy.md` records the traced dependencies and owner decisions.
- `docs/adr/0088-amendment-09-curated-only-cutover.md` is the proposed superseding decision; it is not accepted.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The existing decision requires v1 readability; the newly chosen direction retires it. | `docs/adr/0088-amendment-07-source-chrome-version.md`; owner decisions recorded in TASK-DK0434 | The accepted decision and chosen direction differ. | This does not authorize deleting stored records or accepting a draft ADR. |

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
- The ADR remains draft pending human review. Detailed preview failure and unsupported-edition behavior require owner-reviewed design.
- `make verify-docs` stops at the seam check because unrelated TASK-DK0414 has unanswered Definition fields; scrub and harness tests did not run.

## Terminal Status
- **Current state:** Draft decision written; no production or data changes. Human review and verification remain open.
- **Next action:** Align the settings design and unsupported-edition behavior, verify the draft, and request human review and acceptance.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```
