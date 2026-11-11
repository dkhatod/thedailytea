---
id: TASK-DK0127
title: "Prototype editor desk paper settings"
owner: "Dhruv Khatod"
branch: ""
base: "566c4dff8c68b4677625ee604516b15aaf35108b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-04"
updated: "2026-11-11"
---

## Goal

Create a standalone Editor’s Desk paper-settings mockup for design review and a reusable creative brief for an independent agent.

## Non-goals

Do not change production settings, persistence, or backend behavior.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Make the editorial metaphor clarify the connection between choices and the paper, not merely decorate settings.
- **Raw material:** Existing SettingsSurface, frontend design guidance, and the owner’s approved Editor’s Desk concept.
- **Method and tools:** Build a standalone HTML design study with sample data and reversible interactions, preserving the existing application.
- **Independent proof:** Check the HTML and interactions in a browser where available; run the appropriate repository gate.
- **Rewritten ask:** Create a calm, tactile editorial settings study with paper left and settings right, and write an independent creative prompt.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Review the existing settings and design rules.
2. Build a self-contained, interactive study under docs/mockups/settings.
3. Verify and prepare the independent-agent prompt.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-04T20:20:21+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/settings/editors-desk.html` — standalone design study.
- Independent-agent prompt supplied in the conversation.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: file_exists
  path: docs/mockups/settings/editors-desk.html
- kind: criterion_met
  criterion: Standalone paper-left, settings-right design study.
  evidence: Chrome CDP checks at 1440px and 390px; selecting Technology updates the sample proof, no horizontal overflow, and console is empty.

## Blockers
- none

## Terminal Status
- **Current state:** Ready for owner design review, subject to verification gate.
- **Next action:** Review the mockup and compare other concepts.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
