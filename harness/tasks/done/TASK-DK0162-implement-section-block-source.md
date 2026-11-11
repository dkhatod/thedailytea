---
id: TASK-DK0162
title: "Implement section block source selection"
owner: "Dhruv Khatod"
branch: ""
base: "587a21196ed6199450bfd0361db6c31fc7642b33"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-07"
updated: "2026-11-07"
---

## Goal

Implement and test block source selection that inherits section defaults or explicitly chooses an accessible source, including sources outside section defaults.

## Non-goals

Opening geometry, pagination redesign, Spotify, new source integrations, global resource limits, and historical edition changes. Do not change conflict priority or navigation repetition without specifying and testing the behavior.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve section content, scoped access, existing saved layouts, and explainable placement; separate source eligibility from priority and navigation from full-story duplication.
- **Raw material:** TASK-DK0161, current layout validation and composition services, existing block contracts and tests, and applicable seam rules.
- **Method and tools:** Inspect callers and contracts; record recalls; establish baseline tests; use test-driven development and draft an ADR if a gated path changes.
- **Independent proof:** Service-level tests for inherited and outside-section sources, access isolation, existing layouts, and relevant conflicts; required final-revision verification gate.
- **Rewritten ask:** Implement a compatible first slice of block source selection, using source choice for eligibility rather than priority. Section order decides full-story conflicts absent explicit item selection. Only intentional navigation references should repeat; do not repeat full stories. Resolve further ambiguous behavior with the owner.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect source selection, callers, test fixtures, and seam triggers; record recalls and determine the narrow contract.
2. Write baseline and failing service-level tests; implement the smallest compatible selection change and any required ADR.
3. Run targeted tests and the appropriate final gate; document evidence, blockers, and follow-up decisions.

## Progress
- Owner chose selection as the first slice. A chosen source changes eligibility, not cross-section conflict priority. Ordinary blocks should avoid repeating items; intentional navigation references may point to a full story.
- For capped sections, owner favors block structure over a single shared ranking: give each eligible block one item in block order before filling remaining capacity in block order. Empty blocks reserve no unused space. This may displace section-default content. Apply this to existing saved layouts on their next composition; historical editions remain unchanged.
- Baseline: `uv run pytest backend/tests/test_compose_feed_match.py -q` passed (7 tests), and `uv run pytest backend/tests/test_compose_service.py::test_feed_tags_route_a_source_to_a_section -q` passed (1 test).
- The end-to-end regression test failed before implementation: the outside-source block was empty. The cap previously applied before block assignment.
- Implemented linked-source eligibility, block-scoped assignment, capped reservations, and a structured block parameter for outside-feed matches. Targeted composition and validation tests passed (84 tests). Existing layouts use the new cap rule on their next compose; this slice does not alter stored editions.

## Recall
### 2026-11-07T01:46:27+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-07T01:46:27+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/services/compose.py` and `backend/tests/test_compose_service.py`
- `docs/adr/0050-block-source-selection-and-section-caps.md` (proposed; owner review required)
- `docs/composition.md` and `docs/composer-design.md`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: uv run pytest backend/tests/test_compose_service.py backend/tests/test_compose_feed_match.py backend/tests/test_layout_service.py -q
  result: 84 passed
- kind: gate_passed
  command: uv run harness/bin/harness.py task update TASK-DK0162 --status READY_FOR_REVIEW
  result: make verify-fast passed
- kind: criterion_met
  criterion: Outside-source selection stays block-scoped and cannot read another user's source.
  evidence: test_section_assigns_outside_source_only_to_its_block and test_explicit_block_source_does_not_read_another_users_source.
- kind: criterion_met
  criterion: Capped sections reserve one item per eligible block in order.
  evidence: test_capped_existing_blocks_each_get_an_item_before_filling and test_section_assigns_outside_source_only_to_its_block.

## Blockers
- ADR-0050 is proposed and requires human review. Placement-aware claiming and retry after a placement failure remain separate work; this slice does not resolve them.

## Terminal Status
- **Current state:** Backend slice passed the fast gate and is ready for review.
- **Next action:** Review ADR-0050 and plan the settings and placement slices.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
