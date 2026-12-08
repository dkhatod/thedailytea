---
id: TASK-DK0099
title: "Ship the digest preset and the dominance rule"
owner: "Dhruv Khatod"
branch: ""
base: "2e91b710af4d737d344cea49e1fb4c0db19b0b3f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0093", "TASK-DK0098"]        # needs the looks and the editor
created: "2026-11-01"
updated: "2026-11-01"
---

## Goal

Make the paper denser where the reader asks for it, without a second kind of
setting. Two parts:

1. **A `digest` preset:** a section of `brief` or `line` blocks at full width,
   holding many short entries on a page. It adds no role and no style; it is a
   preset of looks that already exist.
2. **A dominance rule:** a page where one `lead` or `story` placement covers
   more than a threshold of the page's rows scores worse, so one enormous story
   cannot silently take the whole page. The threshold is **measured** on the
   ADR-0033 benchmark fixtures, then set. The rule applies only to `lead` and
   `story` blocks, so a deliberate digest page is never penalised.

Design: `docs/composer-extensibility.md` §3 (E3), §4; ADR-0042.

## Non-goals

- No global density weight. A count weight has no effect (the solve key sorts
  by drops first), and an entry-count target conflicts with
  `ENTRY_MAX_PER_PAGE` and with a lead page.
- No paper-level *Dense · Balanced · Airy* setting. It is deferred until the
  solver exists.
- No change to a ranker, to the pool, or to the page contract.
- No grid areas and no template key.

## Definition

- **Beyond the ask:** the threshold is a measurement, not a taste. Run the
  ADR-0033 fixtures, record the row share of the largest placement on each
  page, and set the threshold from that distribution. The rule must never
  change which items print, only where they sit, so a reader loses nothing. The
  digest preset must look right with an all-newsletter source mix, because the
  default reader never leaves it.
- **Raw material:** `docs/composer-extensibility.md` §4; ADR-0042;
  `docs/adr/0033-a-sections-pages-are-a-budget.md` (the benchmark shapes);
  `backend/app/composition/arrange.py` (`score`, `candidates`);
  `backend/app/core/papers.py` (`LAYOUT_PRESETS`);
  `docs/composer-design.md` §5 (the objective).
- **Method and tools:** test-driven. One scoring term with its own test; a
  fixture that measures the threshold and prints the distribution. Keep the
  term off for every block whose role is not `lead` or `story`.
- **Independent proof:** `test_dominance_term_only_applies_to_lead_and_story`;
  `test_dominance_never_changes_the_placed_set` (items in = items out);
  `bench_compose_solver` style measurement printing the row-share distribution
  the threshold came from; a golden compose of the digest preset.
- **Rewritten ask:** "Add a digest preset built from existing looks, and one
  measured dominance term for lead and story blocks that never changes which
  items print."

## Budget
- max_attempts: 3
- max_duration: 5h
- max_tool_calls: 60

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

1. `harness recall --domain composition --domain layout --for TASK-DK0099`.
2. Measure: row share of the largest placement per page on the ADR-0033
   fixtures. Record the distribution in the ADR.
3. Add the term to `score`, gated on role. Tests from the Definition.
4. `digest` preset in `LAYOUT_PRESETS`, with a golden compose.
5. Make the preset reachable from the editor's "Add a section" list (it reads
   the preset table, so this may need no code).
6. Gate: `--status READY_FOR_REVIEW --full` (the preset is visible).

## Progress
- 2026-11-01: task created from `docs/composer-extensibility.md` §4 and
  ADR-0042.

## Recall
<!-- `harness recall --domain D --for TASK-DK0099` appends one `### ` line per domain. -->

## Artifacts
- ADR-0042 (drafted, merged with the code)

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
make verify-full
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
