---
id: TASK-DK0291
title: "An edition carries several stories, with a lead"
owner: "Dhruv Khatod"
branch: ""
base: "4cafb8e9f85aab760e2d4e52b3559dd56bff2703"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

An edition carries **several stories, with a lead**: the sequence gives page one to the lead, gives the other stories
pages of their own with their own heads, and holds only what genuinely does not fit. Today one item takes the whole
edition and the rest are `held.not-in-this-edition`.

## Non-goals

- The banker and the craft layer. This changes what an edition *is*, not how a page ends.
- Choosing the exact page count (owner decision, below).
- The legacy composer (`services/compose.py`, v8). The new intent path is what this changes.

## Definition

**Reading.** Verified from the artifacts, not inferred: `long-read`'s material holds **four articles**
(`On having zero motion`, `Be outside for the sunrise`, `The states come for OpenAI`, `Diesel of Discontent`) and the
plan **prints one**; the other three carry `held.not-in-this-edition`. `image-heavy`: **5 items, 1 prints** — all eight
page heads say `Youthful freak s--t`. So the paper is one story with sections, and a section mark ("4 — Sacred margins")
reads like a second story because nothing else ever appears.

The owner has decided the direction: **several stories with a lead**, and asked whether an edition should have a
**default page count** so a long lead does not swallow the day.

**Assumptions.** (1) The head machinery already supports many pieces (pages carry `identity`/`running_title` per
segment); what is missing is the *sequence* that places more than one item and the pagination that crosses item
boundaries. (2) A fold across an item boundary is today unrepresentable (it raises `HeadUnstated`), so multi-item
composition must decide whether folds may cross items or not. (3) The lead is chosen once (`_choose_lead` or the
sequence's page one) and must stay one author.

**Ambition.** Goal beyond the goal: a day with four good stories reads as a paper with four stories and one lead, and a
reader can tell where each begins — which is the thing the owner could not do by eye.

**Rewritten ask.** Place several items in one edition: page one is the lead, each other story opens on a page with its
own head and deck, and the sequence states why each story has the space it has. Hold only what does not fit, and name it.

**Falsifiers.**

1. `long-read`: at least three of its four items print, each opening under its own title; the held set is smaller than
   today's and each remaining hold names the reason.
2. A page that opens a new item states that item's title (not the previous story's running head), asserted on the plan.
3. The lead is still one item, and the sequence names it once.
4. Page-level rules survive across the boundary: no page prints one story under another's head; a picture never overtakes
   text; the accounting still closes.
5. Page counts for all four snapshots and both shapes, estimate and measured, reported with the pass named.

**Decided by the owner, 2026-11-11.**

| question | answer | what it means |
|---|---|---|
| the page count | **a range, 4 to 16** | material decides within the range: a thin day is not padded to 8, a heavy day is not truncated at 8. Two editions may differ a lot in size, and that is the point |
| when the lead is longer than its share | **hold the rest, and name it** | the other stories wait for the next edition with a reason on each; the paper stays one coherent read per day |
| the phone | **same stories, more pages** | A4 aims inside 4–16; the phone carries the same stories in the same order at whatever page count results. One paper, two paginations — not two papers |

So the sequence's job is: place the lead, then the other stories, until the edition reaches the range's ceiling or the
material runs out — never past 4 unless the day is genuinely thin, and never padded to reach 4.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan

1. Sequence: place N items, lead first, each with its own head and a stated reason for its space.
2. Pagination: cross item boundaries without printing one story under another's head.
3. Assert the five falsifiers; rebuild once and report both passes.

## Progress
- <date>: <what happened, what was decided>

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- **The loop's fallout table** (measured at `1bd07a9` with the loop in place; each row is a test that
  moved, why it moved, and what happened to its claim). This is the checklist the loop commit
  carries; nothing in it is discovered late.
  | test | why it moved | its claim |
  |---|---|---|
  | `intent::test_a_held_item_is_a_justified_omission_with_a_reason` | the second item now prints | kept: a held item carries a reason (fixture now binds the ceiling) |
  | `intent::test_a_held_item_without_a_destination_prints_no_link` | same | kept: what is not printed is stated, with no link |
  | `intent::test_a_held_item_names_the_edition_not_a_slice` | same, and the code is `held.lead-fills` | kept: the close page names a product reason |
  | `page_head::test_a_page_of_a_second_item_states_that_items_head` | item `first` prints | kept and strengthened: each item states its own head |
  | `fold::test_a_held_list_page_survives_and_names_every_held_story` | `closing_edition`'s second item prints | kept: the close page survives a fold and lists the held |
  | `segments::test_no_page_prints_material_under_a_title_that_is_not_its_own` | a page may open another item | kept: a page prints under its own piece's head |
  | `segments::test_a_block_that_is_neither_printed_nor_excluded_is_a_finding` | pages of two items in one contract | kept: every block is accounted (needs a per-item check_contract) |
  | `slice::test_the_fixture_slice_reconciles_on_both_shapes` | same | kept: pages reconcile with the source (per item) |
  | `slice::test_the_fixture_repeats_emphasis_without_replacing_paragraphs` | same | kept |
  | `slice::test_a_picture_that_already_printed_is_a_repeat_exclusion_not_a_second_print` | same | kept |
  | `slice::test_the_fixture_holds_an_item_and_says_so` | the fixture's item now prints | kept: an item the edition cannot carry is stated |
  | `pagination::test_the_tracked_fixture_paginates_without_findings_on_both_shapes` | more items print | kept |
  | `pages::test_the_paginator_still_fits_every_page_under_a_plan` | page count changes | kept: no page is taller than its box |
  | `page_roles` x3 | more pages, roles by edition number | kept |
  | `dispositions::test_counts_never_float_off_the_source` | a ledger over one body, pages of two | kept: printed + excluded = source, per item |
  | `lead::test_no_sequence_is_the_whole_contract...` | the contract digest changed | kept: the shape is the same, the digest is a golden and moves once, in the loop commit |
  | `multi_item` baseline | its purpose was "one item prints" | **retired**: replaced by the two-item text assertion |
  | `vocabulary` | two new codes | register rows, in the loop commit |
- **Blocked on:** `check_contract` and `reconcile` must be scoped per item (each page's ranges
  resolved against `Page.item`'s body). Without that, the loop reports `range.length-mismatch`,
  `range.text-not-in-source` and `ledger.count` on the pages of the edition's other items.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| <one sentence a reader would recognise> | `<exact command>` or `path/to/artifact.json` -> `<field>` | <the number or the pass count> | <what this does not cover> |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
