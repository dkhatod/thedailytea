---
id: TASK-DK0101
title: "Close short pages with whole fillers"
owner: "Dhruv Khatod"
branch: ""
base: "2e91b710af4d737d344cea49e1fb4c0db19b0b3f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0100"]        # shares the write path and the placement reasons
created: "2026-11-01"
updated: "2026-11-07"
---

## Goal

> **Withdrawn 2026-11-08 (ADR-0060).** Dropped: a short page stays short, and
> `page_fill` remains advisory. This record stays as the rejected design, because
> every restraint rule it needed was a rule about filler not looking manufactured.

Close the bottom of a short page with something worth reading. A section that
ends ragged today gets no help: `page_fill` warns and nothing fills it.

Done means: after the holdover pass, a page gap of at least 3 rows takes one
whole filler unit — a brief or a line from the section's own unplaced items,
then a pull-quote from a story on that page. Never clipped text. One unit per
page. Never the paper's last page. After filler, `page_fill` is a target
(within 1 row), not a warning at 4.

Design: `docs/composer-extensibility.md` §3 (E5), §6; ADR-0041.

## Non-goals

- No clipped or rewritten text. `composer-design.md` §12 holds.
- No `Summarizer` seam. Pull-quotes use the deterministic rule in
  `composer-design.md` §10.
- No new look and no new reading unit.
- No filler on the last page and none on page 1 below the lead's deck.

## Definition

- **Beyond the ask:** filler that reads forced is worse than white space. The
  restraint rules are the feature: only when the gap is ≥ 3 rows, one unit per
  page, the unit covers ≥ 60% of the gap, and the unit must be true content
  from the reader's own pool. If nothing fits, the page stays honest and short.
  A reader can turn the whole thing off.
- **Raw material:** `docs/composer-extensibility.md` §6; ADR-0041;
  `docs/composer-design.md` §10 (the soft bottom and the pull-quote rule) and
  §12 (text is never rewritten); `docs/page-contract.md` (`page_fill`);
  `composition/page_contract.py`.
- **Method and tools:** test-driven, with a fixture page that has a known gap
  of 2, 3 and 6 rows. Pull-quote extraction is a pure function with the
  character bounds as its test.
- **Independent proof:** `test_gap_of_two_rows_stays_empty`;
  `test_gap_of_three_rows_takes_one_unit`; `test_one_filler_unit_per_page`;
  `test_filler_never_on_the_last_page`; `test_filler_never_pages_below_the_lead`;
  `test_pull_quote_uses_the_deterministic_rule`;
  `test_filler_covers_sixty_percent_or_is_skipped`; `test_page_fill_is_a_target_after_filler`.
- **Rewritten ask:** "Fill a short page bottom with one whole unit from the
  reader's own content, under the restraint rules, and turn `page_fill` into a
  target."

## Budget
- max_attempts: 3
- max_duration: 5h
- max_tool_calls: 60

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

1. `harness recall --domain composition --domain rendering
   --for TASK-DK0101`.
2. Filler candidate order: unplaced brief → unplaced line → pull-quote.
3. Restraint rules, each with its own test from the Definition.
4. `page_fill` becomes a target within 1 row. Adjust the contract gate.
5. Settings switch, through the editor's save path.
6. Gate: `--status READY_FOR_REVIEW --full`.

## Progress
- 2026-11-01: task created from `docs/composer-extensibility.md` §6 and
  ADR-0041.

## Recall
<!-- `harness recall --domain D --for TASK-DK0101` appends one `### ` line per domain. -->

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
