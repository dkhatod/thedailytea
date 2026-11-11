---
id: TASK-DK0095
title: "Explain why a block is on the page"
owner: "Dhruv Khatod"
branch: ""
base: "2e91b710af4d737d344cea49e1fb4c0db19b0b3f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0093"]        # needs resolved looks and frozen facets on the placement
created: "2026-11-01"
updated: "2026-11-11"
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
- 2026-11-08: `presented_as` was already stored on every placement
  (`walk.presented_display`), so nothing new is written: the task is a read.
- 2026-11-08: copy lives in one module (`layout/why.ts`) with a test that parses
  `docs/composition.md` §5 and fails on any documented code without a sentence.
  That test found the appendix itself was incomplete — `placed_by_block` was
  written by the walk but missing from the reason table — so the row was added.
- 2026-11-08: the popover is a native `popover`, so Escape, light dismiss and the
  focus return are the platform's. The only JS is `aria-expanded`, kept in sync
  from the panel's own `toggle` event.
- 2026-11-08: two findings from the browser, both real:
  (a) the paper is in the DOM twice (placed sheets and the readable fallback), so
  a panel id keyed by placement collided — now `$props.id()`;
  (b) Escape closed the popover **and** left the story, because the reader's own
  handler does not ask whether anything was open. Both handlers now defer to an
  open popover (`popoverOwnsEscape`), so one press does one thing.
- 2026-11-08: the panel no longer repeats the headline. Duplicating the heading
  inside the dialog made a screen reader read every front-page headline twice,
  and the task's own rule is that the popover prints no item content.
- 2026-11-08: mounted where a reader has one story in view — the article surface
  and the readable fallback. Not inside the placed sheet: a control there would
  either shift a measured row or sit unreadably small, and the sheet is a replica
  of the printed page.

## Recall
<!-- `harness recall --domain D --for TASK-DK0095` appends one `### ` line per domain. -->

## Artifacts
- none yet

## Claims
- kind: command_ran
  command: npx vitest run (frontend)
  result: pass (1176 tests, 120 files)
- kind: command_ran
  command: npx playwright test tests/why-here.e2e.ts tests/reader.e2e.ts
  result: pass (45 tests)
- kind: command_ran
  command: npx svelte-check --threshold error
  result: pass (0 errors, 0 warnings)
- kind: criterion_met
  criterion: a keyboard opens the popover, and Escape closes it without leaving
    the story
  evidence: tests/why-here.e2e.ts — focus, Enter, aria-expanded true, Escape,
    panel hidden, aria-expanded false, article still on screen
- kind: criterion_met
  criterion: every reason code has a sentence, and no code is printed as prose
  evidence: why.test.ts parses docs/composition.md §5 and asserts a non-empty
    sentence per code that does not contain the code itself
- kind: criterion_met
  criterion: it prints no item content
  evidence: whyHere.render.test.ts asserts the body text and the headline are
    absent from the panel
- kind: criterion_met
  criterion: nothing new is stored
  evidence: no backend change; the popover reads `reasons` and
    `display.presented_as`, both already on the placement

## Blockers
- none

## Terminal Status
- **Current state:** work complete, awaiting review
- **Next action:** review; the `arranged` reason stays out until the solver
  (TASK-DK0076) exists, and the design doc now says so.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-full
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
