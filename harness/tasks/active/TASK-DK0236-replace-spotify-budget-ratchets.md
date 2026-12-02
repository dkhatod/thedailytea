---
id: TASK-DK0236
title: "Replace Spotify budget ratchets with real splits"
owner: "Dhruv Khatod"
branch: ""
base: "67a3391429a0af8ef0d63ce02bca0d1cb6199433"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

Replace the stack budget ratchets with real module splits and add a testable privacy invariant for connected-account responses.

## Non-goals

No inherited main debt in this task; no new dependency; no reader-visible behavior change.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Seventeen budgets were raised; AGENTS.md forbids raising a ceiling instead of designing a module.
- **Questions asked:** Owner approved full green-stack scope and local commits only.
- **Beyond the ask:** Fix the two real ADR mismatches found by the scout: the 403 message and the unimplemented reactive 401 retry, or amend the ADR when the cheaper honest choice is right.
- **Raw material:** scripts/size_budgets.json diff, backend/app/config.py, worker.py, plugins/manifest.py, services/ingest.py, test_fetch.py, ADR-0118.
- **Method and tools:** Scout split map, TDD, check_sizes, lint-imports, backend fast and slow tests on a fresh DB.
- **Independent proof:** check_sizes shows no stack-caused ratchet and no new breach; the authorization-header cache test fails under a naive cache.
- **Rewritten ask:** Split the grown modules back under their recorded budgets and pin the personal-response cache invariant.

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
- **Current state:** reactive 401 retry implemented in plugin_fetch.py; docs/plugins.md describes the rule; uncommitted.
- **Next action:** commit, integrate with #112-#115, run final gates.
- **PR:** #114
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
