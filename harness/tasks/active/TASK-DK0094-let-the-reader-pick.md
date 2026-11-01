---
id: TASK-DK0094
title: "Let the reader pick a look and a width"
owner: "Dhruv Khatod"
branch: ""
base: "2e91b710af4d737d344cea49e1fb4c0db19b0b3f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0093", "TASK-DK0098"]        # looks, and the editor that saves the choice
created: "2026-11-01"
updated: "2026-11-01"
---

## Goal

Let the reader shape a block. Each block gets two controls: **Look**
(Automatic, Story, Brief, Line, Row, Tile, Agenda) and **Width** (Automatic,
Narrow, Half, Wide, Full). Both are optional keys on the block in the layout:
`look` and `width`. A source card gets one shortcut that edits that block.
Saving refuses an unknown look name or width, and reading falls back to the
default.

Done means: a reader changes a Spotify block to a compact list, recomposes, and
sees rows. The page contract still holds, and a role rule beats a width.

Design: `docs/looks-and-arrangement-design.md` §2, §7, §8, §14; §18 D1, D2.
This task is T4 of that design's main track.

## Non-goals

- No free positioning and no drawn page areas (design §16.9).
- No solver. Automatic is a single recipe here; TASK-DK0076 adds the search.
- No live preview drawn from today's items (design §16.13). The menu shows the
  look name and one line of what it does.
- No new look and no new facet.
- No schema bump. Both keys are optional in schema 3 (D2).

## Definition

- **Beyond the ask:** a reader must not be able to make an ugly paper. A role
  rule beats a width: a lead is never Narrow, and a story needs span ≥ 6, so
  the block prints at the nearest legal width and the reason says `role`. An
  unknown value is refused on save and never reaches a page. Automatic is the
  default for both keys, so a reader who ignores the menu still gets a good
  paper.
- **Raw material:** `docs/looks-and-arrangement-design.md` §2, §7, §8 and §18
  D1, D2; `backend/app/core/papers.py` (the schema-3 preset shape);
  `docs/layout-and-rendering.md` §3 (bundle import drops unknown keys);
  `docs/page-contract.md` (the span limits); ADR-0017.
- **Method and tools:** test-driven. Write the three backend tests first, then
  the Playwright test. Validate on save in one place, and keep the read path
  tolerant. Svelte 5 with the svelte MCP docs; a menu, not a drag target.
- **Independent proof:** `make verify-full`. `test_block_look_round_trips`
  proves the value survives save and read. `test_unknown_look_refused_on_save`
  proves a bad value cannot reach a page. The Playwright test proves the reader
  can see the change, which no unit test can show.
- **Rewritten ask:** "Add two optional, validated block keys, `look` and
  `width`, with a menu and a source-card shortcut, where Automatic is the
  default and a role rule beats a width."

## Budget
- max_attempts: 3
- max_duration: 5h
- max_tool_calls: 60

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

1. `harness recall --domain layout --domain frontend --for TASK-DK0094`.
2. Optional keys in schema 3, on save and on read. Tests:
   `test_block_look_round_trips`, `test_unknown_look_refused_on_save`.
3. Role beats width, with reason `role`. Test:
   `test_lead_is_never_narrow`.
4. Look and Width menus on the block, with Automatic first.
5. Source-card shortcut. Test: `test_source_shortcut_edits_block`.
6. Playwright: change a Spotify block to List, recompose, see rows.
7. ADR for the layout change. Gate: `--status READY_FOR_REVIEW --full`.

## Progress
- 2026-11-01: task created from `docs/looks-and-arrangement-design.md` §15 T4.

## Recall
### 2026-11-01T21:49:13+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0094` appends one `### ` line per domain. -->

## Artifacts
- layout-schema ADR (drafted here, merged with the code)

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
