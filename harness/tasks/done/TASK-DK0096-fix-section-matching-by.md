---
id: TASK-DK0096
title: "Fix section matching by tag and type"
owner: "Dhruv Khatod"
branch: ""
base: "2e91b710af4d737d344cea49e1fb4c0db19b0b3f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # first task of the programme (docs/composer-extensibility.md §10)
created: "2026-11-01"
updated: "2026-11-11"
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
- 2026-11-01: implemented. `editions.Source` now carries the source's own
  `tags` from `load_sources` (one query, no new round-trip). `_feed_match` reads
  one `Feed` normaliser (`_feed_of`): `feed.{aliases,tags,types}` and the older
  top-level `{aliases,tags,types}` both work, and tags are compared with the
  source's tags only. `_selection_as_section` is gone: a block's `selection`
  goes through the same normaliser, so the two shapes cannot drift. The stale
  function reference in `docs/composer-design.md` §3.2 is corrected.

## Recall
### 2026-11-01T16:31:44+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-01T16:35:14+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0096` appends one `### ` line per domain. -->

## Artifacts
- `backend/app/repositories/editions.py` — `Source.tags`; `load_sources` reads
  `s.tags`.
- `backend/app/services/compose.py` — `Feed`, `_names`, `_feed_of`; rewritten
  `_feed_match`; `_selection_as_section` removed.
- `backend/tests/test_compose_feed_match.py` — seven pure unit tests over the
  matcher (no database).
- `backend/tests/test_compose_service.py` — three integration tests
  (`test_feed_types_keeps_a_video_out_of_the_front_page`,
  `test_feed_tags_route_a_source_to_a_section`,
  `test_the_front_page_preset_still_fills`).
- `backend/tests/compose_fixtures.py` — `seed_source(tags=...)`,
  `_paper(tags=...)`.
- `docs/composer-design.md` §3.2 — the tolerant reader is `_feed_of`.

## Claims
- kind: command_ran | `uv run pytest backend/tests/test_compose_feed_match.py -q` → 7 passed.
- kind: command_ran | `make verify-fast` → passed on this revision (831 passed, 6 skipped; svelte-check 0 errors).
- kind: criterion_met | `feed.types: ["article"]` excludes a `video` candidate: unit `test_feed_types_filters_by_kind`, integration `test_feed_types_keeps_a_video_out_of_the_front_page`.
- kind: criterion_met | `feed.tags: ["tech"]` matches a source tagged `tech` and not one whose name holds a `t`: unit `test_feed_tags_match_source_tags`, `test_one_letter_tag_does_not_match_a_name`.
- kind: criterion_met | Older top-level shapes keep working: `test_older_top_level_shape_still_selects`, `test_a_block_selection_uses_the_same_vocabulary`.
- kind: criterion_met | Empty feed takes every linked source: `test_empty_feed_takes_every_linked_source`.
- kind: criterion_met | Golden compose still fills the front page: `test_the_front_page_preset_still_fills`.
- kind: file_exists | `backend/tests/test_compose_feed_match.py`.

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW.
- **Next action:** human review. No schema change: the seam touch on
  `repositories/editions.py` reads an existing column. No reason code and no
  ranker changed, so the reason-code appendix is untouched.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
