---
id: TASK-DK0095
title: "Explain why a block is on the page"
owner: "Dhruv Khatod"
branch: ""
base: "2e91b710af4d737d344cea49e1fb4c0db19b0b3f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0093"]        # needs resolved looks and frozen facets on the placement
created: "2026-11-01"
updated: "2026-11-01"
---

## Goal

Show the reader why a block is on the page. Each block gets a "Why here?"
popover. It reads the stored structured reasons and prints three facts in plain
words: which source matched, how the composer presented the block
(`presented_as`: look, width, and role), and which constraint moved it. It never
prints a reason code as prose and never shows item content.

Done means: a reader can open the popover with a keyboard, read the deciding
reason for any block, and close it with Escape. Nothing new is stored.

Design: `docs/looks-and-arrangement-design.md` §10, §14. This task is T5 of
that design's main track.

## Non-goals

- No new reason code. The solver's `arranged` reason is TASK-DK0076.
- No new stored data. The popover reads reasons that already exist.
- No editor UI and no diagnostic page for authors.
- No logging of item content (hard invariant).

## Definition

- **Beyond the ask:** the copy is written for a reader, not for a debugger:
  "From Ars Technica", "Fits the page at half width". One reason is named as the
  deciding one, so a reader is not given a list to interpret. The popover is
  keyboard reachable, has a visible focus ring, and is reachable on a touch
  screen. A missing reason says so, and does not invent one.
- **Raw material:** `docs/looks-and-arrangement-design.md` §10;
  `docs/composition.md` (reason kinds and codes); the reason records in the
  stored edition for a real composed fixture; `docs/paper-page-design.md` for
  the vocabulary of spans.
- **Method and tools:** test-driven. One copy table from code to sentence, with
  a test that every code in the enum has a sentence. Svelte 5 with the svelte
  MCP docs, or the existing popover component if one exists. Playwright for the
  keyboard path.
- **Independent proof:** a render test that the popover lists the matched
  source and the `presented_as` copy for a fixture edition, plus a keyboard
  open and close test. A test that every reason code has a sentence.
  `make verify-full`.
- **Rewritten ask:** "Add a keyboard-reachable 'Why here?' popover that turns
  the stored structured reasons into three plain sentences, with the deciding
  reason named."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

1. `harness recall --domain composition --domain frontend --for TASK-DK0095`.
2. Copy table: reason code → one sentence, with params filled in.
   Test: `test_every_reason_code_has_a_sentence`.
3. Popover component and its mount on a block. Render test: matched source and
   `presented_as` are shown; the deciding reason is marked.
4. Keyboard path: open, move focus, Escape closes. Playwright test.
5. Gate: `harness task update TASK-DK0095 --status READY_FOR_REVIEW --full`.

## Progress
- 2026-11-01: task created from `docs/looks-and-arrangement-design.md` §15 T5.

## Recall
<!-- `harness recall --domain D --for TASK-DK0095` appends one `### ` line per domain. -->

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
make verify-full
```
