---
id: TASK-DK0100
title: "Fill spare space with earlier stories"
owner: "Dhruv Khatod"
branch: ""
base: "2e91b710af4d737d344cea49e1fb4c0db19b0b3f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0098"]        # the promotion setting needs the editor
created: "2026-11-01"
updated: "2026-11-07"
---

## Goal

> **Withdrawn 2026-11-08 (ADR-0060).** Not planned: holdovers are a design note,
> not work. The slow-day case this task existed for is answered by a block's
> archive fill (ADR-0059). The record stays so nobody reopens the ground without
> reading why it was left.

Fill a section's spare space with stories the reader did not get to, and never
with more pages. Today `select()` cuts an aged item as `cut_window` before the
ranker sees it, so a good story from three days ago is lost even when the page
has room.

Done means: after a section's walk, a fill pass puts the best holdover into
each gap of at least 3 rows; a holdover never displaces a fresh item and never
adds a page; the placed item gets its own edition entry and the reason
`{kind: "placement", code: "promoted_holdover", params: {age_days}}`; and the
reader has one switch for it.

Design: `docs/composer-extensibility.md` §3 (E4), §5, §9; ADR-0041.

## Non-goals

- No `extend` mode. The budget stays a cap (ADR-0033).
- No filler and no pull-quotes: TASK-DK0101.
- No ranker change. The section's own ranker order decides.
- No new UI beyond the one switch and the two *Advanced* values.

## Definition

- **Beyond the ask:** the write path is the real risk. `services/compose.py`
  assumes every placement came from a selected `(section, block)` pair, so a
  promoted item has no row path. Build that path explicitly and test it, rather
  than bending the existing one. Admission needs its own age rule **before**
  the window filter, or the pool never offers the item. Determinism must
  survive: the pass runs on cached measurements and breaks ties by ranker
  score, then by item id.
- **Raw material:** `docs/composer-extensibility.md` §5; ADR-0041;
  `services/compose.py` (the write path and `pending_by_version`);
  `composition/pipeline.py` (`select`, the cut reasons);
  `docs/composition.md` (reason kinds); ADR-0033 (the budget).
- **Method and tools:** test-driven. One stage function with a pure signature;
  a fixture pool with an aged item that the window would cut. Measure the
  extra cost on the ADR-0033 benchmarks, since the pass runs per section.
- **Independent proof:** `test_holdover_fills_a_gap_of_three_rows`;
  `test_holdover_never_adds_a_page`; `test_holdover_never_displaces_a_fresh_item`;
  `test_holdover_admitted_before_the_window_cut`;
  `test_promoted_item_gets_its_own_entry_and_reason`;
  `test_promotion_is_deterministic`; the benchmark stays within the +50% / 1.5 s
  limit.
- **Rewritten ask:** "Add a fill pass that promotes an earlier unread story
  into a spare gap, with its own admission rule, entry and reason, and never
  more pages."

## Budget
- max_attempts: 3
- max_duration: 6h
- max_tool_calls: 80

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

1. `harness recall --domain composition --domain editions
   --for TASK-DK0100`.
2. Admission rule before the window filter, with
   `test_holdover_admitted_before_the_window_cut`.
3. Fill pass after `_fit_section`: gap ≥ 3 rows, one item per gap.
4. Write path: entry plus `promoted_holdover` reason. Extend the reason
   appendix.
5. Settings: the switch and the two *Advanced* values, through the editor's
   save path.
6. Determinism and benchmark tests.
7. Gate: `--status READY_FOR_REVIEW --full` (the setting is visible).

## Progress
- 2026-11-01: task created from `docs/composer-extensibility.md` §5 and
  ADR-0041.

## Recall
<!-- `harness recall --domain D --for TASK-DK0100` appends one `### ` line per domain. -->

## Artifacts
- ADR-0041 (drafted, merged with the code)

## Claims
<!-- Fill at READY_FOR_REVIEW. Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- none yet

## Blockers
- Withdrawn by ADR-0060. Not blocked on work: blocked on a decision that was
  made — the owner dropped this capability. Reviving it needs a new ADR.

## Terminal Status
- **Current state:** WITHDRAWN (ADR-0060)
- **Next action:** none. Read ADR-0060 before proposing it again.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-full
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
