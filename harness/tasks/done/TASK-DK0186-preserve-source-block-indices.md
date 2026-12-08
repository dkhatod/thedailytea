---
id: TASK-DK0186
title: "Preserve source block indices when dropping a lead plate"
owner: "Dhruv Khatod"
branch: ""
base: "4fb9574ab96bc8c303e7dce02e12aa938272e0c9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-08"
---

## Goal

Reproduce and resolve the suspected source-block index shift when the composer removes a lead plate. Full-story placements must refer to the original structured body and preserve all printable blocks, or explicitly record any omission.

## Non-goals

Do not modify saved editions or source versions. Do not introduce generated editorial copy or redesign page composition.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Real-source experimental plans covered one fewer body block than the original and recorded no cut. `without_plate` removes a matching image block before later placement indices are calculated. This is a hypothesis, not yet a proven root cause; first reproduce with a synthetic item and the real consumer.
- **Questions asked:** Owner selected a measured real-story comparison and approved first resolving the source-block issue or finding a safe workaround. Align separately before any changed contract or other user-visible behavior as required.
- **Beyond the ask:** Check every original block index, continuation links, images, and explicit cuts, not only the final heading. Preserve existing-edition behavior.
- **Raw material:** `backend/app/composition/walk_state.py` `without_plate`; `backend/app/composition/walk_story.py`; `frontend/src/lib/layout/page.ts` `partBlocks`; private TASK-DK0185 local experiment if still available. Do not put source article content in tests or logs.
- **Method and tools:** Recall composition guidance; create a minimal synthetic full-story case with an image before trailing text, force the plate-removal path, and test the existing renderer contract. Follow TDD after design approval.
- **Independent proof:** A failing consumer-level regression before the change, then passing coverage showing original body indices and continuation pages; required final verification gate.
- **Rewritten ask:** Verify whether dropping a lead plate shifts stored source block ranges, and fix any confirmed integrity defect without changing old editions or silently dropping content.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Recall composition rules and independently reproduce the suspected shift with synthetic content.
2. Align on any contract-sensitive fix and add a consumer-level regression.
3. Implement the smallest safe correction; verify full block coverage, continuation, and existing behavior.

## Progress
- 2026-11-08: TASK-DK0185 compared two full-story plans from real sources. One source had 39 body blocks; both plans covered indices 0–37 with no cut, leaving a non-empty final heading outside the recorded ranges. Instrumentation confirmed `without_plate` was called in each plan and reduced that body from 39 blocks to 38 by removing the plate's body block at index 8. This shifts later measurement indices relative to the original body supplied to the renderer. Needs a synthetic reproduction and consumer-level confirmation.

- A synthetic composer regression in `backend/tests/test_composition_plate_indices.py` failed as expected: the composer emitted range 0–2 for four source blocks with no cut. The frontend consumes inclusive indices against the original body.
- Changed `without_plate` to retain the original body and clear only the lead image reference. The regression now passes. The owner approved ADR-0063 on 2026-11-08. Existing editions are not modified.
- `uv run pytest backend/tests/test_composition_layout.py backend/tests/test_composition_plate_indices.py -q -k 'not reader_page_limit_omits_a_long_story_and_places_the_next'`: 47 passed, 1 deselected. Broader focused composition selection: 159 passed, 6 skipped, 1460 deselected, including the known parallel TASK-DK0183 `page_limit` failure. Ruff checks and formatting passed for the touched Python files. Full verification remains pending.
- `check_real_coverage.py` composed each of 10 previously authorized real-source items individually. Each plan reported zero cuts and covered each original body-block index exactly once. This is placement coverage, not visual or accessibility proof.

## Recall
### 2026-11-08T04:05:26+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/experiments/embeddinggemma/real-plans.private.json` and `real-results.private.json` are private local experiment artifacts; use synthetic data in durable tests.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- Pending reproduction and verification.

## Blockers
- none

## Terminal Status
- **Current state:** A candidate correction and synthetic regression exist; focused tests pass. The broader gate is blocked by parallel TASK-DK0183's known failing page-limit test. ADR-0063 is accepted by the owner.
- **Next action:** Review behavior and verify original-body coverage in the real-source preview; run the applicable full gate when the parallel failure is resolved.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
