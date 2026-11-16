---
id: TASK-DK0380
title: "A feed fetches the full story"
owner: "Dhruv Khatod"
branch: ""
base: "22da2f920107ed0c2edd9be9cf4dd9f1d61830d8"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-16"
updated: "2026-11-16"
---

## Goal

When a feed item is an excerpt, the feed source fetches the linked page and extracts the full story (on by default, a per-source switch off), so BBC News and Ars Technica stories can be features instead of rundown rows.

## Non-goals

No headless browser. No paywall bypass. No change to the curated engine beyond the facts it already reads.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Owner, 16 Nov: on by default; BBC's and Ars's feeds carry only excerpts today (17 of 27 real RSS items).
- **Questions asked:** Default on or opt-in (owner: on). ADR shape, rate limits and robots policy go to the owner in the ADR.
- **Beyond the ask:** Suggest BBC News and Ars Technica as news sources where the sources card suggests sources; record each fetch outcome as a structured fact.
- **Raw material:** plugins/rss, app/plugins/feedparse.py (trafilatura already), the fetch layer (ctx.http, SSRF guard), the real corpus excerpts.
- **Method and tools:** One warm DeepSeek delegate (DK0374, facts and excerpts), ADR first, TDD with recorded pages.
- **Independent proof:** Recorded BBC and Ars pages extract to full bodies; a paywall and a robots refusal keep the excerpt; the facts no longer mark them excerpts.
- **Rewritten ask:** Make an excerpt feed print its stories in full, politely and safely.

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
1.
2.
3.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-16T15:40:43+00:00 plugins: INBOX, INBOX, INBOX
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
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
