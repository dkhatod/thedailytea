---
id: TASK-DK0229
title: "One vocabulary for the errors a reader can see"
owner: "Dhruv Khatod"
branch: ""
base: "30dd2bce93dd9dab5657ec69bee3d9a2803ec4ca"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "api"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Every failure a reader can see has one shape: an `AppError` with a stable, snake_case `code` and an
`http_status`, documented once, and mapped by the browser from the code — never parsed from prose. Done means:
a registry (code, status, one line of meaning, which surface reads it) that a test keeps in step with the
classes; no bare `HTTPException(status_code=..., detail="… prose …")` left on a reader-facing route; two codes
that mean the same thing collapsed to one; and the frontend's tables keyed by code with a test that a new code
cannot be added without a line in the copy.

## Non-goals

No change to the success shapes, no new error *policy* (what should be a 409 versus a 422 is the
existing decision), no i18n, no logging change, no retry semantics. It does not touch the plugin `FailureKind`
closed set — that is the plugin boundary's vocabulary (`docs/plugins.md` §6) and it stays as it is; this task
maps it, once, in one place.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Two readings of "standardize the errors": (a) rename codes to a scheme,
  (b) make the existing shape complete and enforced. I chose (b): the repo already has `AppError` with
  `code`/`http_status` and one deliberate mapping table for source failures
  (`services/sources.py:464`, kinds to reader codes). What is missing is *coverage and enforcement*, not a new
  scheme — renaming would churn the frontend and the docs for no gain.
- **Questions asked:** the owner asked for this after seeing `source_not_found` beside `unsupported_source` in a
  merge test. No question needed: those two are correct and deliberate (a missing page is not an unsupported
  source). The gap is the bare `HTTPException(422, detail="Invalid cursor")` on two reader-facing routes, which
  returns prose where the product promises a code.
- **Beyond the ask:** a professional would make the vocabulary **checkable**: a single table generated from the
  classes (so a class without a line is a red test), a test that no two classes share a code, and a test that
  every code the frontend writes copy for still exists in the backend. That turns "we have error codes" into
  "we cannot ship an undocumented one".
- **Raw material:** `backend/app/core/errors.py` (`AppError`), `backend/app/services/sources.py:460-500` (the
  refusal-code table and its docstring), the two bare `HTTPException`s at `api/v1/sources.py:630` and `:656`,
  `backend/tests/test_source_plugin_add_db.py` (what a reader actually sees), the frontend's copy tables
  (`frontend/src/lib/paper/sources.ts` `ERRORS`/`PLUGIN_ERRORS`, `emptyNote`), `docs/plugins.md` §6, and
  `docs/auth-and-api.md` for the response shape.
- **Method and tools:** enumerate every `AppError` subclass and every raised code from the code, not from
  memory; build the registry as data with a test that walks the classes; replace the two prose exceptions with
  typed ones; then grep the frontend for code-string keys and cross-check both directions.
- **Independent proof:** (1) a test that walks `AppError.__subclasses__()` and fails on a class missing from
  the registry, and on a duplicate code; (2) a test that every code in the frontend's tables exists in the
  backend registry (so copy cannot outlive a code); (3) a request-level test per changed route asserting the
  code, not the prose.
- **Rewritten ask:** "Give every reader-facing failure one documented shape: a registry the classes are tested
  against, no prose details on a reader route, one code per meaning, and a frontend that maps codes it can
  prove still exist."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Enumerate from code: every `AppError` subclass (file, class, code, status), every `HTTPException` on a
   v1 route, and every code the frontend's tables name. Write the three lists in this task before changing
   anything.
2. Build the registry as data (`backend/app/core/error_codes.py` or a table in `errors.py`), with a test that
   walks the classes and fails on a missing or duplicate entry.
3. Replace the two `HTTPException(422, detail="Invalid cursor")` raises with a typed error; keep the status.
4. Collapse any code that means the same as another (name each pair and the one that survives).
5. Cross-check the frontend tables against the registry, both directions, with a test.
6. Document the shape in `docs/auth-and-api.md` (one paragraph + the registry as the source of truth).


## Progress
- 2026-11-11: opened from the merge review. The source refusal codes are already deliberate and documented; the gap is the two prose `HTTPException`s and the absence of a registry a test can hold the classes to.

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
