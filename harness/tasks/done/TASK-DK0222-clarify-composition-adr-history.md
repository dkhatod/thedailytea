---
id: TASK-DK0222
title: "Clarify composition ADR history and current proposals"
owner: "Dhruv Khatod"
branch: ""
base: "ffb8ec416fd4cf077910b0e4db32447dde0f14d4"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "docs"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-10"
updated: "2026-11-11"
---

## Goal

Clarify the status and succession of composition ADRs so a reader can distinguish historical rules, current implementation, and proposed changes.

## Non-goals

Do not implement composition changes, rewrite history, accept proposals, or edit ADR drafts owned by the concurrently working manager.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner approved a focused cleanup of the affected composition and image ADRs, preserving accepted decisions and distinguishing proposals from implementation.
- **Questions asked:** The owner approved the recommended historical links and supersession approach; proposed capabilities remain proposals pending human review.
- **Beyond the ask:** Make the decision trail navigable and avoid treating private handoff notes as product evidence or a proposal as an accepted invariant.
- **Raw material:** ADRs 0072 and 0075 with amendments, their cited code and studies, and owner decisions in this conversation.
- **Method and tools:** Compare status and links against current documents; add concise historical notices and a navigable decision map without editing concurrent drafts.
- **Independent proof:** Run the docs verification gate and check every new local link and stated status against its target.
- **Rewritten ask:** Clarify the historical and current composition decision trail without rewriting accepted history or claiming proposed changes are implemented; verify the links and docs gate.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect ADR status and concurrent drafts; identify safe files to edit.
2. Add historical notices and a concise navigation map.
3. Verify links and the documentation gate; record evidence.

## Progress
- 2026-11-10: Added historical notices and a proposed replacement for repeat-image handling. Existing proposed promotion and device amendments remain untouched. Recorded the difference between suppression and divider evidence as a lesson.

## Recall
### 2026-11-10T23:51:31+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0075-amendment-03-image-repeats.md`
- `docs/adr/0072-amendment-01-vocabulary.md`, `docs/adr/0074-the-picture-pays-and-the-cue-names-its-block.md`, and three earlier ADR-0075 proposals.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The docs gate accepts the decision trail. | `make verify-docs` | seam gate and scrub passed; 110 harness tests passed | Composition behavior and concurrent backend changes |
| A local link check finds the linked ADRs. | `docs/adr/0075-amendment-03-image-repeats.md` and five updated ADR headers | All local links in the six documents resolved | Human acceptance or implemented behavior |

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
- none

## Terminal Status
- **Current state:** The owner accepted ADR-0075 amendment 03 as policy; implementation is pending. Concurrent edits to amendment 02 need reconciliation.
- **Next action:** The manager reconciles the concurrent amendment 02 draft with accepted amendment 03 and reviews implementation evidence.
- **PR:** not requested
- **Merge commit:** not applicable

## Verification

``` bash
make verify-docs
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
