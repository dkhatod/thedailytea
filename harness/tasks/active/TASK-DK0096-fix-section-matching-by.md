---
id: TASK-DK0096
title: "Fix section matching by tag and type"
owner: "Dhruv Khatod"
branch: ""
base: "2e91b710af4d737d344cea49e1fb4c0db19b0b3f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # first task of the programme (docs/composer-extensibility.md §10)
created: "2026-11-01"
updated: "2026-11-01"
---

## Goal

Make a section's `feed` select the items it says it selects. Two bugs block
every reader control, because a reader cannot route a source to a section.

1. `_feed_match` reads `types` only at the section's top level. The default
   preset writes `feed.types: ["article"]`, so the front page admits every kind
   of item.
2. `editions.Source` carries no `tags`, so `set(source.name) & tags` compares a
   tag with the **letters** of a source name. A real tag never matches, and a
   one-letter tag matches by accident.

Done means: `feed.types` filters by item kind, and `feed.tags` matches a
source's own tags, with a test for each. Both older and newer selection shapes
keep working.

Design: `docs/composer-extensibility.md` §2 (finding 3). Capture b75c22a0 holds
the probe that proved both bugs.

## Non-goals

- No new selection operator (no `and`/`or`, no negation, no saved filters).
- No sources UI change. Choosing sources for a section is TASK-DK0098.
- No change to a ranker, to the pool query or to `select()`.
- No schema change: the layout shape stays as it is.

## Definition

- **Beyond the ask:** one matcher, one normaliser. Read `feed.types` and
  `types`; read `feed.tags` and `tags`; read `feed.aliases` and `aliases`. A
  source's tags come from the repository, not from its name. An empty `feed`
  still means "every linked source", which keeps a brand-new reader's paper
  full. A tag that matches nothing must not empty the paper silently: the
  section's `empty` copy stays the only statement of an empty section.
- **Raw material:** the live probe in capture b75c22a0; `services/compose.py`
  `_feed_match` and `_selection_as_section`; `repositories/sources.py`
  (`LinkedSource`, which has `tags`); `repositories/editions.py` `Source`;
  `core/papers.py` `DEFAULT_LAYOUT`; `docs/composer-design.md` §3.2 and §13.
- **Method and tools:** test-driven, and write the failing test from the probe
  first. Extend the `Source` snapshot the composer already receives with its
  tags (`LinkedSource` already has them), rather than adding a query. Keep the
  matcher static and pure so it stays unit-testable.
- **Independent proof:** a test that `feed.types: ["article"]` excludes a
  `video` candidate; a test that `feed.tags: ["tech"]` matches a source whose
  tag is `tech` and does **not** match one whose name contains a `t`; a golden
  compose that still fills the front page.
- **Rewritten ask:** "Make `feed.types` filter by item kind and `feed.tags`
  match a source's own tags, through one tolerant matcher, with the probe's two
  cases as tests."

## Budget
- max_attempts: 3
- max_duration: 3h
- max_tool_calls: 40

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

1. `harness recall --domain composition --for TASK-DK0096`. Read the probe and
   `_feed_match` first.
2. Extend the edition `Source` snapshot with `tags`, fed from `LinkedSource`.
3. One normaliser: `feed.types` or `types`; `feed.tags` or `tags`;
   `feed.aliases` or `aliases`.
4. Tests: `test_feed_types_filters_by_kind`,
   `test_feed_tags_match_source_tags`, `test_one_letter_tag_does_not_match_a_name`,
   `test_empty_feed_takes_every_linked_source`.
5. Golden: the front page still fills from the preset.
6. Gate: `harness task update TASK-DK0096 --status READY_FOR_REVIEW` (fast; the
   diff touches `backend/app/composition/`, which is gated, so cite this task
   in the reason appendix note if a reason changes — none should).

## Progress
- 2026-11-01: task created from `docs/composer-extensibility.md` §2 and §10.

## Recall
<!-- `harness recall --domain D --for TASK-DK0096` appends one `### ` line per domain. -->

## Artifacts
- none yet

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
