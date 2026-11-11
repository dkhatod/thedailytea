---
id: TASK-PG0033
title: "Fix newsstand edition load failure"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "f24ad247406fb33d355a009c9c205ea1730f7fc8"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

An authenticated reader can open an existing newspaper edition from the newsstand.

## Non-goals

Do not change the edition design or unrelated features.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The reported 502 masks a failed edition API request; diagnose the real local data before changing behavior.
- **Questions asked:** none needed — one reasonable approach.
- **Beyond the ask:** Fix the underlying error and protect existing editions against regression.
- **Raw material:** The authenticated request, local edition data, backend exception, and existing tests.
- **Method and tools:** Reproduce the request, inspect the failure, add focused coverage, and fix its cause.
- **Independent proof:** The affected edition request and regression test pass after the fix.
- **Rewritten ask:** Restore opening existing editions and prove the failing request works without weakening user isolation.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Reproduce and isolate the edition-detail failure.
2. Apply the existing additive migration operation without changing the unknown revision stamp.
3. Verify the affected requests and record the remaining migration mismatch.

## Progress
- Local database revision 000000000020 is absent from this checkout, whose head is 000000000018. The editions.notes column was missing. Added the nullable column under the migration advisory lock; did not change the revision stamp.
- Merged main into the weather branch, renumbered its migrations to 0019 and 0020, and applied the missing recipes migration locally without deleting weather data.

## Recall
### 2026-11-11T04:40:31+00:00 editions: INBOX
### 2026-11-11T04:48:57+00:00 schema: INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Existing migration: `backend/migrations/versions/20261102_0900_0015_edition_notes.py`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Both local editions open | Authenticated HTTP requests to the edition detail and reader routes | Both routes returned 200 for each edition; previously detail returned 500 and reader returned 502 | Does not reconcile the database migration history or prove other schemas are current. |
| Fresh databases can apply the merged migrations | Disposable Postgres database and `uv run python scripts/migrate.py` | Upgrade reached 000000000020; recipes and weather tables exist | Does not prove an upgrade from every historical branch. |
| Migration graph and weather tests pass | `uv run pytest backend/tests/test_migration_graph.py backend/tests/test_weather_prefs.py -q` | 25 passed | Does not cover the frontend. |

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
- Frontend `npm run check` fails on ten errors in pre-existing untracked solar and session files. Those files were left unchanged.

## Terminal Status
- **Current state:** Reader repaired and main merged into feat/smt-homepage; frontend type checking remains blocked by untracked work.
- **Next action:** Resolve the separate untracked solar and session type errors before the full gate.
- **PR:** none
- **Merge commit:** e2eb8a1

## Verification

Authenticated HTTP checks against both local edition detail and reader routes: 200 for each.
