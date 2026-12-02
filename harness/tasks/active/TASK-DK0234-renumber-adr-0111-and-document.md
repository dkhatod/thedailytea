---
id: TASK-DK0234
title: "Renumber ADR-0111 and document local DB setup"
owner: "Dhruv Khatod"
branch: ""
base: "9b19174a543aa400c0a9ee77f0b69c61d8c0da16"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

Renumber the Spotify ADR to the next free number and update every reference; document the local DB revision needed by the stack.

## Non-goals

No code, no PR push, no change to the design decisions.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The collision is real: another branch accepted a different ADR-0111 later. The ADR itself says to renumber on merge.
- **Questions asked:** Owner approved full green-stack scope and local commits only.
- **Beyond the ask:** Search every branch for the final number and add a stale-reference check, not just rename the file.
- **Raw material:** Both ADR files with 0111, docs README and index, the setup guide, harness task artifacts, harness.toml doc triggers.
- **Method and tools:** Targeted edits, grep for stale references, make verify-docs and make verify-fast.
- **Independent proof:** No stale 0111 reference remains in the stack and both gates pass at the final revision.
- **Rewritten ask:** Renumber the Spotify ADR and document the DB revision, with every reference checked.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1.
2.
3.

## Progress
- <date>: <what happened, what was decided>

## Recall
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
| ADR 0111 reference is gone from PR #112 | `git grep -n -E 'ADR[- ]?0111|adr/0111-connected' -- .` | no hits; file renamed to 0118 | Child PR branches still carry old references until merged |
| Local DB revision is documented | `docs/connect-spotify.md:121` | head 0022 required; later DBs need deliberate migration | No migration was run in this lane |
| verify-docs has no new failure | `make verify-docs` before and after | identical logs; same 7 inherited scrub findings | Gate is not green until the scrub lane lands |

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
- hy4 implementer model unavailable; using available implementers with the same brief.
- No commit until findings are shown to the owner.

## Terminal Status
- **Current state:** docs renumbered and DB guidance added; uncommitted on spotify-connect.
- **Next action:** merge gate cleanup into this base, then propagate 0118 to child branches.
- **PR:** #112
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
