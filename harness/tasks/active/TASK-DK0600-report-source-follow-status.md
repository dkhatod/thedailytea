---
id: TASK-DK0600
title: "Report source follow status per newspaper"
owner: "Dhruv Khatod"
branch: "refactor/postgres-foundation"
base: "45b6dccd8c5e4a5b8cd72f89ec0f48e4000c4566"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-12"
updated: "2026-12-12"
---

## Goal

Report whether this paper already follows the source, independently of account recognition.

## Non-goals

No migration, archive policy change, client change or database reset.

## Definition
- **Assumptions and readings:** No migration, archive policy change, client change or database reset.
- **Questions asked:** Owner chose the foundation ADR and follow fix before a baseline replacement.
- **Beyond the ask:** The second paper can receive an already-following result on its first link.
- **Raw material:** PostgreSQL links, SourceRepository.link, the follow service and the source API.
- **Method and tools:** Exercise the API on PostgreSQL across two papers and repeat the follow.
- **Independent proof:** Exercise the API on PostgreSQL across two papers and repeat the follow.
- **Rewritten ask:** Report whether this paper already follows the source, independently of account recognition.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** Report whether this paper already follows the source, independently of account recognition.
- **Plausible failure:** The second paper can receive an already-following result on its first link.
- **Falsifier:** Exercise the API on PostgreSQL across two papers and repeat the follow.

## Plan
1. Confirm the failure on the base.
2. Change only the responsible boundary.
3. Exercise the API on PostgreSQL across two papers and repeat the follow.

## Progress
- 2026-12-12: Isolated the change from unrelated work in the original checkout.

## Recall
### 2026-12-12T18:48:50+00:00 schema: none
### 2026-12-12T18:51:23+00:00 sources: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Proposed ADR-0150 and `backend/tests/test_paper_library_api.py`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| A recognized feed is new to the second paper only on the first link. | Focused PostgreSQL run below | 6 passed, 19 deselected; new test failed before the fix | Concurrent requests and publication behavior |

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
- `backend/tests/test_source_manager_db.py:154` fails at `assert before["items"]` before removal on both dc15f646 and this change, same isolated PostgreSQL 17 cluster. Root cause open.

## Terminal Status
- **Current state:** Focused API checks and Ruff on four changed files passed. No gate by owner request. Isolated cluster stopped.
- **Next action:** Investigate the empty baseline edition separately before claiming publication coverage.
- **PR:**
- **Merge commit:**

## Verification

``` bash
uv run pytest -q backend/tests/test_{source_manager_db,paper_library_api}.py -k 'another_readers_paper_and_source or removing_a_link or adding_and_removing_a_source or existing_feed or following_a_removed_source or a_feed_link_is_followed' --durations=10 -p no:randomly --tb=short
```
