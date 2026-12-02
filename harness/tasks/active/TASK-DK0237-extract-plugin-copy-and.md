---
id: TASK-DK0237
title: "Extract plugin copy and fix the 403 message"
owner: "Dhruv Khatod"
branch: ""
base: "26a6d1999a3921202e81d04404a923d3ac25953f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "onboarding"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

Extract the static plugin copy out of SourceManager.svelte and make the Spotify 403 message match ADR-0111.

## Non-goals

No redesign, no new component state, no change to unrelated source flows.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The 44 added lines are static data; a .ts module is enough. The 403 allowlist case currently tells the reader to reconnect, which cannot help.
- **Questions asked:** Owner approved full green-stack scope and local commits only.
- **Beyond the ask:** Run the two Playwright files that cover the add menu and Connect Spotify if browsers can be installed.
- **Raw material:** SourceManager.svelte lines 92-135, sources.ts 670-677, ADR-0111 decision 7, size_budgets.json SourceManager entry.
- **Method and tools:** Svelte-code-writer and core-bestpractices skills; svelte-check, Vitest, Playwright, check_sizes.
- **Independent proof:** SourceManager is 1232 lines with budget restored, svelte-check has 0 errors, and the allowlist message appears at the consuming surface.
- **Rewritten ask:** Move the static copy table to its own module, restore the budget, and show the ADR message for a 403.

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
| Allowlist 403 says the ADR sentence | `npm run test:unit -- --run src/lib/paper/sources.test.ts` | RED 1 failed, GREEN 74/74 passed | No browser flow was exercised |
| SourceManager fits its budget | `wc -l` and `scripts/size_budgets.json` | 1232 lines, budget 1232; table byte-identical in pluginCopy.ts | Other backend breaches keep check_sizes red until integration |
| Frontend checks pass | `npm run check`; `npm run test:unit -- --run`; svelte-autofixer | 0 errors/warnings; 1460 passed; issues [] | Two pre-existing autofixer suggestions remain |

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
- **Current state:** 403 message fixed and static copy extracted; uncommitted on spotify-connect-ui.
- **Next action:** propagate ADR renumber from #112, then run e2e and final gates.
- **PR:** #115
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
