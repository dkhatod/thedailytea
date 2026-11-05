---
id: TASK-DK0091
title: "Give every item a shared facet view"
owner: "Dhruv Khatod"
branch: ""
base: "2e91b710af4d737d344cea49e1fb4c0db19b0b3f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # looks T1 of docs/looks-and-arrangement-design.md §15
created: "2026-11-01"
updated: "2026-11-01"
---

## Goal

Give every item one typed view, called **facets**, so any block can show it in
any look. A facet is a short string or a small record: title, subtitle, art,
time, duration, place, badge. One adapter per item type builds the facets from
stored payload. A block resolves its look from the layout, then falls back to
the type default. `ROLES` becomes name-keyed, so a role carries its own name.

Done means: the composer, the measure step and the frontend can all read the
same strings, and a composed edition is unchanged byte for byte.

Design: `docs/looks-and-arrangement-design.md` §4 (facets), §5 (look
catalogue), §7 (resolving a look), §14 (tests). This task is T1 of that
design's main track. It is not yet accepted by a human; the ADR "Looks and
facets" is part of this task.

## Non-goals

- No new looks. `line`, `row`, `tile` and `agenda` are TASK-DK0093.
- No `look` or `width` key on a block, and no save-time validation. That is
  TASK-DK0094.
- No change to the solver, `solve` or the recipes.
- No visual change: no frontend component reads facets yet. That is
  TASK-DK0092.
- No schema change and no migration. The facets are derived, never stored, in
  this task. Freezing them on a placement is part of TASK-DK0093.
- No new source type and no new adapter input.

## Definition

- **Beyond the ask:** keep one string in one place. The measure step and the
  page draw the same facet, so a reserved row count cannot disagree with the
  printed text (RULE-006). Make facets a pure read of stored fields: no
  network, no database write, no fallback fetch. Make `ROLES` name-keyed so a
  position in a list never names a role. Log nothing: facets hold item
  content.
- **Raw material:** `docs/looks-and-arrangement-design.md` §4.1, §4.2, §5,
  §7; `docs/page-contract.md` (units and their limits); ADR-0017 (columns and
  panels); `backend/app/composition/plan.py` and the measure module beside it;
  the real `item_versions` payloads in the test fixtures, not a summary of
  them.
- **Method and tools:** test-driven. Write the failing test name first, from
  §14. Use one adapter function per item type in a new module, a frozen
  dataclass for the facet record, and a table-driven test per adapter. Keep
  `resolve_look` tolerant on read, as `blocks_of` already is. Run
  `import-linter` to keep the new module inside the composition layer.
- **Independent proof:** `make verify-fast`. The golden
  `test_deterministic_compose` must stay byte-identical, which shows no
  behaviour changed. A test that every facet string is a stored field or a
  substring of one shows the view does not invent text. A test that a drifted
  payload yields empty facets and never raises shows a bad item cannot break a
  page.
- **Rewritten ask:** "Build one typed, derived view of an item that the
  measure step and the frontend both read, plus a look registry that resolves a
  look from layout, then type default, without changing a single composed
  byte."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

1. `harness recall --domain composition --domain layout --for TASK-DK0091`.
   Read `plan.py`, the measure module and `docs/page-contract.md` first.
2. Facet record and adapters. Tests: `test_facets_are_views_of_stored_fields`,
   `test_facets_ignore_drifted_payload`, `test_facets_when_uses_itemtime`.
3. Look registry: name → unit, with the type-default table from §6. Keep one
   source of truth for the names. Test: `test_legacy_layout_resolves_type_default`.
4. `ROLES` name-keyed. Test: `test_roles_are_name_keyed`.
5. Golden: `test_deterministic_compose` unchanged byte for byte.
6. Draft ADR "Looks and facets" (`docs/adr/`). Record D1 (block width is a
   reader control; the non-goal is about text column counts), D2 (additive
   schema-3 keys) and D3 (facets frozen on the placement).
7. Gate: `harness task update TASK-DK0091 --status READY_FOR_REVIEW` (fast).
   The diff touches a gated path, so a human merges the ADR with the code.

## Progress
- 2026-11-01: task created from `docs/looks-and-arrangement-design.md` §15 T1.

## Recall
<!-- `harness recall --domain D --for TASK-DK0091` appends one `### ` line per domain. -->

## Artifacts
- ADR "Looks and facets" (drafted here, merged with the code)

## Claims
<!-- Fill at READY_FOR_REVIEW. Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- none yet

## Blockers
- none

## Terminal Status
- **Current state:** not started
- **Next action:** step 1 of the Plan
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
