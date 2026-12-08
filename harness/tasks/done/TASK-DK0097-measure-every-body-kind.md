---
id: TASK-DK0097
title: "Measure every body kind or refuse it"
owner: "Dhruv Khatod"
branch: ""
base: "2e91b710af4d737d344cea49e1fb4c0db19b0b3f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0091"]        # facets name the body kinds; T1 owns the module
created: "2026-11-01"
updated: "2026-11-01"
---

## Goal

Close the silent-overflow hole. Today an item body with a kind `measure.py`
does not know reserves **zero** rows, and the renderer then overflows a page
the contract cannot see. A new reading unit also prints at the `story` type
size, silently, because `ROLE_TYPE_PX` has a `"story"` fallback.

Done means: every body kind maps to a measurer in one registry; an unknown kind
with a declared box is clamped and used; an unknown kind with no box measures
as a `brief` and records a structured reason; and an unknown reading unit is an
error, never a `story`.

Design: `docs/composer-extensibility.md` §7; ADR-0040.

## Non-goals

- No new look and no new source type. The looks are TASK-DK0093.
- No change to `ROLES` name-keying: TASK-DK0091 does that.
- No change to the page contract's row maths or to `_fit_section`.
- No plugin-supplied measurer. A plugin supplies a declared box, not code.

## Definition

- **Beyond the ask:** the composer must fail loud in tests and stay calm in
  production. An unknown unit is an assertion in the test suite and in the
  contract gate; at compose time an unknown kind with no box still prints, as a
  brief, and says so in a reason. Zero rows is never a legal answer.
- **Raw material:** `backend/app/composition/measure.py` (the `rows_of` body
  switch, `ROLE_TYPE_PX`, `BLOCK_STYLES`); `docs/page-contract.md` §4;
  `docs/composer-extensibility.md` §7; ADR-0040; the fixture payloads that
  carry each body kind.
- **Method and tools:** test-driven. Build the registry from the kinds that
  exist today, then add the fallback. Table-drive the tests over the registry
  so a new kind without a measurer fails the suite.
- **Independent proof:** `test_unknown_kind_never_reserves_zero_rows` (the
  regression that this task exists for); `test_unknown_kind_with_box_is_clamped`;
  `test_unknown_unit_is_an_error`; `test_registry_covers_every_kind`. A
  composed fixture page keeps its row total, so no page changes shape.
- **Rewritten ask:** "Make body measurement a registry with a declared-box
  fallback, so an unknown kind can never reserve zero rows and an unknown unit
  can never borrow the story size."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

1. `harness recall --domain composition --domain layout --for TASK-DK0097`.
2. Registry: kind → measurer, built from the kinds `rows_of` handles today.
3. Declared box: read `box.rows`, clamp to `[1, rows of one page]`.
4. Fallback: unknown kind and no box → measure as `brief`, reason
   `{kind: "measure", code: "unknown_kind", params: {kind}}`.
5. Remove the `"story"` fallback in `ROLE_TYPE_PX`; add the assertion to the
   contract gate.
6. Tests from §14 of the looks design plus the four above. Extend the reason
   appendix (`docs/composition.md`).
7. Gate: `--status READY_FOR_REVIEW` (fast). The diff is gated (composition),
   so the reason appendix changes with it.

## Progress
- 2026-11-01: task created from `docs/composer-extensibility.md` §7 and
  ADR-0040.

## Recall
<!-- `harness recall --domain D --for TASK-DK0097` appends one `### ` line per domain. -->

## Artifacts
- ADR-0040 (drafted, merged with the code)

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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
