---
id: TASK-DK0489
title: "Events plugin keeps what an events page needs (image, venue, price; no past events)"
owner: "Dhruv Khatod"
branch: ""
base: "8261d4f0e0f18e814974b7972ad5d256f9605073"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-28"
updated: "2026-11-28"
---

## Goal

<One or two sentences. What does "done" mean? Be precise enough that the
final claim can be verified against it.>

## Non-goals

<What this task deliberately does NOT touch.>

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** An events page cannot be art without each event's image and venue. The all_events plugin drops both today (EventsCapture: image 45/45 on the site vs 0/45 in payload; venue null 45/45 because the live class is `locationdotdotted`, not `location`), and it keeps past events (21/45 at fetch). Reading: fix the plugin's extraction and freshness inside the plugin SDK boundary, not compose-time patches.
- **Questions asked:** Owner (2026-11-28): fix the plugin before the events art study → "fix it now". Event times print in the venue's clock, with the zone named only when it differs from the reader's → accepted; that print rule belongs to the forms work, so this task only guarantees that the venue zone reaches the facts.
- **Beyond the ask:** Make the parser resilient to class drift (match on structure or prefix and count the nulls), report per-field coverage on each fetch, and prove it against the real saved page, so the next silent drift is loud.
- **Raw material:** The saved live page and analysis in `harness-local/agent-workflow/evidence/events-capture/` (DATA-REPORT.md, analysis.json), `plugins/all_events/`, `backend/app/curated/facts/adapters/all_events.py`, `docs/plugins.md`, and the corpus `harness-local/corpus/real/live-2026-11-28-events.json`.
- **Method and tools:** Red tests first on a tracked minimal extract of the real page (provenance recorded); plugin SDK only (`ctx.http`); test only the modified files (test_plugin_all_events, the facts adapter tests if touched).
- **Independent proof:** A fresh fetch through the product host for user dk0368's London source shows image, venue and address coverage near the site's coverage, and 0 past events beyond the grace window; the facts adapter yields `art` and `place` facets for them.
- **Rewritten ask:** Make the all_events plugin keep each event's image, venue, address and price, parse locations robustly against today's markup, and drop events already past, proved by red tests on a real extract and by a fresh product fetch with per-field coverage.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The facts adapter and the events art study (Week Ahead) receive image, place and future-only events.
- **Plausible failure:** Tests pass on a hand-made fixture while live markup differs again; image URLs that are thumbnails get upscaled later.
- **Falsifier:** Red tests on the real saved page extract; a fresh product fetch with per-field coverage counts; image native size recorded.

## Plan
1. Red tests on a tracked minimal extract of a fresh London render (SHA-256 + selection rule recorded).
2. Extend the plugin's stdlib HTMLParser: class tokens by prefix; additive payload keys image, venue, address, price; drop events older than the 12 h grace (mirrored constant + an equality test against ITEM_TIME_GRACE).
3. Facts adapter emits picture and place; optional `When.zone` (data only, no rendering); ADR-0088 amendment drafted for the gated adapter/contract change; a coverage table from a fresh London fetch.

## Progress
- 2026-11-28: EventsPlugin (59527774) recall (plugins) + DESIGN (`harness-local/agent-workflow/evidence/events-plugin/DESIGN.md`). Live render: location 45/45 (`location dotdotted` tokens), image 45/45 with native size, price 3/45.
- 2026-11-28: Manager ruling: mirrored 12 h grace + equality test; optional `When.zone` with no SCHEMA_VERSION bump (optional field, old facts still parse); the zone renders later in the forms work; address split only on the separator, never invented; draft an ADR-0088 amendment for the adapter + `When.zone`.
- 2026-11-28: EventsPlugin built (dc862056 on lane/events-plugin): red 10/39 on base, final 39 passed (manager re-run: 39 passed), ruff/pyrefly clean; fresh London fetch: 45 site cards, 7 past dropped, 38 emitted with image/venue/zone 38/38, address 8, price 3; facts picture/place/zone 38/38; drift falsifier fails loudly; one-command recapture; proposed ADR-0088 amendment 14 (needs a human merge).

## Recall
### 2026-11-28T22:20:03+00:00 plugins: INBOX, INBOX, INBOX, INBOX, INBOX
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
