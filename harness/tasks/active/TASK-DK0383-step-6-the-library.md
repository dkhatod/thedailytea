---
id: TASK-DK0383
title: "step 6: the Library and a paper's source settings, served"
owner: "Dhruv Khatod"
branch: ""
base: "071cbf8ffab81d2a1b858438bd7b57839e57e525"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-16"
updated: "2026-11-16"
---

## Goal

Serve the Library and a paper's source settings on the internal API. The Library lists
the account's sources with search, filter chips, keyset pages and a summary, and it stays
fast at 10,000 sources. A patch sets one paper's link to a source: desk, treatment
(`always_feature` | `list_only` | null) and muted.

## Non-goals

No frontend. No `app/curated/` change. The editor does not read `treatment` yet. No
per-paper desk registry: a desk id is a bounded string the reader states.

## Definition
- **Assumptions and readings:** treatment is per paper, on `profile_sources`, beside
  `desk` (ADR-0092 amendment; manager's reversible choice in the brief). Quiet means the
  source produced no new item in 90 days. Kind means the kinds its plugin declares
  (`plugins.manifest.produces`), because a source's kind tags are reader-editable. The
  schema has no creator column, so search covers name, alias, feed URL and tags.
- **Questions asked:** none needed. The brief fixed the column's home and the filter set.
- **Beyond the ask:** one statement answers a page and its total (`count(*) OVER ()`);
  filters are constants that fold away, so no chip costs a query; bulk edits resolve to
  ids first, so no filter reaches a write.
- **Raw material:** plan §8.0 (Settings at scale, v3, v4), ADR-0092 amendment,
  `docs/data-model.md` §3, `docs/schema.md` §3.3, `settings-v4.html` (TREAT map, KINDS,
  BUNDLES, quiet/fail), `repositories/paper_settings_search.py` (keyset cursor).
- **Method and tools:** red-first DB tests on the route, memguard, ruff, pyrefly, a
  10,000-source seed test with measured times.
- **Independent proof:** another user's source or paper is 404; the query plan of the
  page statement uses the new indexes; the 10,000-source test prints the times.
- **Rewritten ask:** add the Library read paths and the paper-link writes as internal
  FastAPI routes, with one migration, and prove scoping, filters and scale by test.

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
1. One migration: nullable `profile_sources.treatment` with a CHECK, plus the Library's
   two indexes. Applied to the local test DB only.
2. `repositories/library.py`: the page (keyset, total, filters), the summary, and the
   link reads and writes. No by-filter write: a bulk edit resolves to ids first.
3. `services/library.py` and `api/v1/library.py`: the import-linter contract forbids an
   entry point from importing a repository, so a thin service is required.
4. Register the router in `main.py`, regenerate `openapi.json`.
5. Tests: route tests for scoping, filters, cursor, treatment round-trip and bulk; a
   10,000-source test that prints the times.

## Progress
- 2026-11-16: The owner paused this lane to put composition first. Done: migration 0022
  (applied to the local test DB), `repositories/library.py` (all statements executed
  against the real schema in a rolled-back probe). Left: service, routes, registration,
  OpenAPI, tests. See `harness-local/agent-workflow/evidence/dk0396/handoff.md`.

## Recall
### 2026-11-16T22:17:42+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-16T22:17:42+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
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
