---
id: TASK-DK0465
title: "Your shows and the watch list"
owner: "Dhruv Khatod"
branch: ""
base: "e90f62d0b14bc359e2bc5fb03b3eff6532a75af7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-23"
updated: "2026-11-23"
---

## Goal
The paper knows what the reader watches. Caught-up next episodes lead a Your shows strip near the front, watching has its own guaranteed front with stills, and no single channel floods a desk (ADR-0088 a10 §6b).

## Non-goals
No learned model. No new format beyond the closed five. The Your shows strip is a furniture element on the contents spread, not a sixth format. No scraping of watch history beyond what the plugin's API already returns.

## Definition
- **Assumptions and readings:** The owner decided on 22 Nov: a separate watch budget, and a Your shows strip near the front. The AniList plugin already computes per-show progress (`plugins/anilist/anilist/__init__.py:316-335`, `watching()`) and prints it only as prose (":383").
- **Questions asked:** The watch budget and the strip's place (answered). The visual form of the strip and the watch front goes to the owner as a mockup.
- **Beyond the ask:** It revives two dead selector signals: continuity (`History.series_printed` is never filled) and rarity (`source_cadence` is never filled). It replaces a cadence-blind window with "new since your last paper". It adds a per-source cap on a desk front. Each one is measured by the Judge.
- **Raw material:** `evidence/reader-walk/diagnosis.md`, the live and watching corpus days, the plugin, `facts/adapters/anilist.py`, `editor/signals.py`, `editor/desk_plan.py`, ADR-0096 (memory).
- **Method and tools:** Phases by owner of the files. The plugin and facts first (independent); the editor after Ledger9 and with DK0464's memory; presentation after the owner picks a mockup.
- **Independent proof:** Judge checks per day: caught-up episodes printed / in the pool = 100%; creators with a new item since the last paper printed at least once = 100%; at most 3 per source per desk front. The printed share per plugin is reported against the pool, before and after (live day today: youtube 12/105, anilist 1/49, substack 0/97).
- **Rewritten ask:** Make the paper feel like it knows my shows and my channels.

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
1. Facts (now): the plugin emits structured `payload.episode`, `of`, `watched` and `aired_at` on episode items (additive; documented in ADR-0045 and docs/plugins.md). The adapter reads them into ItemFacts (episode, of, a new `watched`), never from the prose. Tests use synthetic payloads; the corpus check uses an existing item that carries "You've watched N".
2. Signals (after Ledger9 and DK0464 phase 2): continuity = the next unwatched episode aired since the last watched one; rarity from cadence; the "new since your last paper" window with a per-source cadence lookback.
3. Room: a separate watch budget (the ledger keys `watch.count` and `watch.minutes`); a per-source cap of 3 per desk front.
4. Presentation (after the owner picks a mockup): the Your shows strip on the contents spread, the cover's Inside plate, and stills for every video on the watch front.
5. Judge: the four checks above in `dev/editors_read.py`.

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
