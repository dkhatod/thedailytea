---
id: TASK-DK0487
title: "Give AniList items typed art and UTC air-time facts"
owner: "Dhruv Khatod"
branch: ""
base: "8261d4f0e0f18e814974b7972ad5d256f9605073"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "plugins"        # foundation | ingestion | composition | layout | onboarding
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
- **Assumptions and readings:** Form work needs real typed facts. At tip the AniList plugin already emits `programme` and `ranking` shapes; only the schedule box lacks one, and no corpus holds art or UTC air-time fields. Routine plugin data extension, owned by the SourceCapture lane.
- **Questions asked:** The owner chose to use existing plugins and allowed plugin improvements that help composition; Spotify is out of bounds. The manager kept the `timezone` config key, so reader-visible output stays byte-identical until FormRoute consumes `airs_at`. web_recipe is a generic scraper; the food page is a labelled stand-in.
- **Beyond the ask:** A hash-recorded real day (live-2026-11-28) with typed shapes, so every form claim rests on real data.
- **Raw material:** The AniList GraphQL API (one recorded response), `plugins/anilist/anilist/__init__.py`, and ADR-0045.
- **Method and tools:** A red/green plugin test on a recorded-response fixture. Proof that the prose digests are byte-identical to tip. A capture manifest with SHA-256.
- **Independent proof:** `airs_at` round-trips exactly to AniList `airingAt`; five prose and picture digests equal tip; the manifest hash was verified by the manager (`7d67eadd…`).
- **Rewritten ask:** Add extraLarge, colour, banner, studios, season and nextAiringEpisode, plus a UTC `airs_at` per schedule row and a `programme` shape on the schedule box, without changing what readers see today. Then capture one real day.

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
### 2026-11-28T20:07:29+00:00 plugins: INBOX, INBOX, INBOX, INBOX, INBOX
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
