---
id: TASK-DK0232
title: "Unblock the gates for the Spotify stack"
owner: "Dhruv Khatod"
branch: ""
base: "94401ab8c0972c7ea98cd125049bb878f7bf481f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "tooling"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

Make origin/main pass `make verify-docs` and `python3 scripts/check_sizes.py`
without hiding failures: scrub must stop flagging web routes named `/home/`,
and the five over-budget files must be split below their budgets with behavior
unchanged. Done means both gates exit 0 on this branch, with existing tests as
the oracle and no budget increase.

## Non-goals

No Spotify code, no PR pushes, no new dependencies, no changes to reader-visible
behavior, no raising a recorded budget to pass a gate.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The seven scrub findings are false positives:
  `/home/post/` is a Substack route, not a user home directory. The five size
  breaches are real ratchet debt, not style notes; a split is preferred to a
  budget edit because AGENTS.md forbids raising a ceiling instead of designing.
- **Questions asked:** owner chose the full green-stack goal, local commits only,
  and hy4 implementers; RULE-004 still requires a findings review before commit.
- **Beyond the ask:** leave a failing-then-passing test for the scrub rule and a
  probe proving check_sizes fails before and passes after each split; record the
  new modules' interfaces so the Spotify stack can carry them without new debt.
- **Raw material:** `harness/bin/scrub.py`, `harness/tests/test_scrub.py`, the
  five files and their tests at origin/main, and the actual failing gate output.
- **Method and tools:** TDD red-green-refactor; hy4-implementer agents on
  disjoint worktrees; python scripts/check_sizes.py; make verify-docs and
  make verify-fast as the final oracles.
- **Independent proof:** the scrub test fails on a web route before the fix and
  passes after, a real `/Users/name/` path still fails, and both gates exit 0 on
  this branch with no budget file increase.
- **Rewritten ask:** make main's two red gates green by fixing the scrub regex
  and splitting the five over-budget files, prove each step with a failing test
  or gate, and leave budgets unchanged.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. TDD: add a web-route scrub case, watch it fail, fix the rule, keep the real
   home-path case failing.
2. Split each of the five over-budget files into a narrow module; run its tests
   unchanged before and after.
3. Run verify-docs, check_sizes and verify-fast; record claims and hand diffs to
   the owner before committing.

## Progress
- 2026-12-02: owner approved full green-stack scope; worktree created at
  origin/main; scouts mapping the exact splits.

## Recall
### 2026-12-02T03:09:10+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008
### 2026-12-02T03:09:10+00:00 ci: RULE-004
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
| Scrub no longer flags Substack web routes | `uv run harness/bin/harness.py scrub` on lane/spotify-gates-cleanup | `scrub clean`, 0 findings, exit 0 (baseline 7) | A line with both an exempt URL and a later real path still uses only its first match |
| Real home paths still fail | `uv run pytest harness/tests/test_scrub.py -q` | 7 passed; `/Users/<name>/`, `/home/<name>/` and `/home/postman/` fail, home/post passes | No Linux user literally named post is detected |
| Harness suite passes | `uv run pytest harness/tests -q` | 114 passed in the agent run | Full verify-fast not run in this lane |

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
- Waiting on scout split maps and hy4 implementation.
- No commit until findings and tradeoffs are shown to the owner (RULE-004).

## Terminal Status
- **Current state:** scrub rule fixed and verified; size splits run separately on lane/spotify-size-cleanup.
- **Next action:** combine cleanup branches, merge into the stack base, run full gates.
- **PR:** none yet
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
