---
id: TASK-DK0557
title: "Google News topics print on topic desks"
owner: "Dhruv Khatod"
branch: ""
base: "5b8c59bb5cc52e367539b5ac30d0aa94b16fee36"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-06"
updated: "2026-12-06"
---

## Goal

A followed Google News section (Technology, Business, ...) prints in its own desk of the paper, with its newsroom count, instead of falling into the general News flow.

## Non-goals

Per-topic Looks beyond showroom; the followed-topic spine (ADR-0134 §5); search and topic-id feeds.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The reader added a Google News Technology source and saw no Technology room. Cause read in code: the plugin states no `topics` or `coverage`, and only a World desk exists. Chose to fix producer and style data.
- **Questions asked:** none needed; the owner said to fix both issues ambitiously.
- **Beyond the ask:** Derive the desk list from the plugin's own TOPICS in a test, so a new Google section without a desk row fails; fix the stale settings desk mirror.
- **Raw material:** ADR-0134 §1.2/§1.4, desks.json, plugins/google_news, recorded feeds in tests/fixtures/google_news.
- **Method and tools:** Failing tests first, style rows as data, then the real reader in agent-browser.
- **Independent proof:** Tests over the plugin's recorded feeds; the desk parity test; the rendered paper in a browser.
- **Rewritten ask:** Make every Google News section print on its own desk, with proof from the plugin fixtures and the real reader.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The composer's desk_for and the settings desk list.
- **Plausible failure:** Hand-written payloads in tests carry topics the real plugin never stated.
- **Falsifier:** Tests run the plugin on recorded feeds, then desk_for; a search feed must stay topic-less.

## Plan
1. Plugin states `topics` and `coverage` for a named Google section.
2. A named desk for a source opens that desk (`stated_rooms`); Practical opens by default. Seven topic desk rows in desks.json, flagged `mute_when_quiet`; settings mirror synced.
3. Copy and links that separate My Sources from Paper settings.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-12-06T18:25:07+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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
| Each Google News section prints on its own desk | `uv run pytest tests/test_google_news_topic_desks.py tests/test_plugin_google_news.py` | pass | not checked in the real reader; full backend suite not run |
| A Section chosen for a source opens an opt-in desk | `uv run pytest tests/test_google_news_topic_desks.py` | pass | production path through curated_compose only exercised in browser |
| Empty topic desks stay off the quiet line | same file | pass | World still named (baseline fixtures) |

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
