---
id: TASK-DK0103
title: "Compose the unsaved draft as a preview"
owner: "Dhruv Khatod"
branch: ""
base: "fe31da9325901f1dc518a18bfb40ba2fc5bdeacf"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"
depends_on: ["TASK-DK0098"]
created: "2026-11-01"
updated: "2026-11-01"
---

## Goal

Compose a layout that is not saved, and return it in the edition read shape.

Done means: the settings page can ask for a preview of its draft and draw what
the next edition would print, without writing an edition and without saving the
layout.

## Non-goals

- No saving. The preview writes no `editions` row and no `item_versions` row.
- No new look, no change to the composer's output, no `COMPOSER_VERSION` bump.
- No public API. SvelteKit calls it; the browser never does.
- No long-term cache and no job queue: the first version composes on request.

## Definition
- **Beyond the ask:** a preview must be *the same* paper, not a lookalike. It
  runs the same `compose` path against the submitted layout, so cuts, quiet
  sections, arrangement and frozen reasons agree with the edition the scheduler
  will make. Anything cheaper (a client mock, a second renderer) is a promise
  the composer may break. The response also carries the cost, so the page can
  degrade to thumbnails instead of hanging.
- **Raw material:** `backend/app/services/compose.py` (the entry that takes a
  layout), `backend/app/services/layouts.py` (the validator to reuse for the
  draft), `backend/app/api/editions.py` (the read shape the page already
  parses), `docs/composer-design.md`, `docs/composition.md`,
  `docs/looks-and-arrangement-design.md` §13 (the cost budget, 1.5 s at the
  largest ADR-0032 shape), ADR-0032, ADR-0033.
- **Method and tools:** test-driven. Reuse the compose service and the layout
  validator; do not add a second matcher or a second placement path. Scope
  every read by `user_id`. The endpoint lives beside the existing edition
  reads, so the OpenAPI client regenerates (doc trigger `auto`).
- **Independent proof:** `make verify-full`. A test that previews a layout with
  one changed look and asserts the placements differ from the saved layout's
  preview and agree with a real compose of the same layout. OpenAPI drift
  passes. A slow test proves the budget on the ADR-0032 shape, or records the
  measured number if it misses.
- **Rewritten ask:** "Add an internal, user-scoped endpoint that composes a
  submitted layout through the real composer and returns it in the edition read
  shape, with its cost, and prove it matches a composed edition."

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
### 2026-11-01T22:25:24+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- design: ADR-0043 (`docs/adr/0043-the-paper-settings-surface.md`)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

## Blockers
- none

## Terminal Status
- **Current state:** NOT_STARTED. Review recorded in ADR-0043.
- **Next action:** step 1 of the Plan.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
