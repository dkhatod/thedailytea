---
id: TASK-DK0235
title: "Prove worker token wiring at the consuming surface"
owner: "Dhruv Khatod"
branch: ""
base: "3af209c9aa9ae182e3f784979fda9e5ab319531d"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

Prove at the consuming surface that a worker fetch passes the instance Spotify app to the token step.

## Non-goals

No new settings, no production code change unless the probe finds a real break.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The existing tests call run_ingest directly with a literal app map, so a worker regression would stay green.
- **Questions asked:** Owner approved full green-stack scope and local commits only.
- **Beyond the ask:** Mutate the worker wiring once in a scratch copy to prove the new test would catch the failure.
- **Raw material:** backend/app/worker.py, backend/app/services/refresh.py, test_source_plugin_add_db.py, test_spotify_ingest_db.py.
- **Method and tools:** TDD with a consuming-surface work_tick test; mutation check; slow DB suite on a fresh head-0022 database.
- **Independent proof:** The test fails when provider_apps is removed and passes on the real worker; the full slow suite stays green.
- **Rewritten ask:** Add a work_tick test that proves the worker hands provider apps to the token step.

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
| pending | pending | pending | pending |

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
- **Current state:** consuming-surface worker test added on lane/spotify-plugin-worker; no production change.
- **Next action:** merge into spotify-plugin with the other #114 lanes.
- **PR:** #114
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
