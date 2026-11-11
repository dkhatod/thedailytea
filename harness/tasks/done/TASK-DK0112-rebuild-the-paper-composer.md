---
id: TASK-DK0112
title: "Rebuild the paper composer study against ADR-0043"
owner: "Dhruv Khatod"
branch: ""
base: "b61ad51068b6c0edf78bfd7c69f7ed0e8f454fcb"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-02"
updated: "2026-11-11"
---

## Goal

A new study, `docs/mockups/settings/composer-v2.html`, that draws the paper
settings surface to ADR-0043's five design rules and the schema's real
vocabulary: sections → blocks, the six looks plus Automatic, four named widths,
`max` per block, pages per section, per-block source narrowing, and a paper pane
with Mockup, Preview and Printed states. Done means the study can be read as a
specification: every control names a key the composer reads.

## Non-goals

- No change to `frontend/`, `backend/`, the schema, `openapi.json`, or any ADR.
- No new composer behaviour and no new capability. `gridcomposer.html` and
  `study-press-room.html` stay untouched as references.
- No real network call. The Preview state is staged, not wired to the
  TASK-DK0103 endpoint.

## Definition
- **Beyond the ask:** The study must be honest about the model, not only
  prettier. It uses the names the code uses (`LOOK_CHOICES`, `WIDTH_CHOICES`,
  `block.max`, `section.cap`, `section.pages`, `section.empty`), so agreeing
  with the study is agreeing to what the composer can print. It states the
  combined outcome as one sentence, because capture 08b2dc14 found that printing
  the combination back is cheaper than a preview and removes the guess. It shows
  the per-block source rule as narrowing, because that is what
  `_blocks_for_section` does.
- **Raw material:** `backend/app/services/layouts.py` (`SECTION_KEYS`,
  `BLOCK_KEYS`, `BLOCK_MAX_MAX`, `EDITION_PAGES_MAX`),
  `backend/app/services/compose.py` (`_blocks_for_section`),
  `backend/app/composition/arrange.py` (`blocks_of`),
  `frontend/src/lib/paper/layout.ts` (`LOOK_CHOICES`, `WIDTH_CHOICES`,
  `WINDOWS`, `KINDS`), `docs/adr/0043-the-paper-settings-surface.md` (design
  rules, decisions 2/3/7), `docs/adr/0042-density-and-arrangement-are-looks.md`,
  `docs/composer-extensibility.md` §9, `docs/looks-and-arrangement-design.md`
  §2 and §5, and both prior studies.
- **Method and tools:** one self-contained HTML file, no build step. Every
  control is reachable by keyboard; a source can be armed with a key instead of
  dragged; sections carry `aria-expanded`; one live region announces each move;
  focus survives a re-render. Reduced motion is respected.
- **Independent proof:** `make verify-docs` (seam check and scrub) plus a read
  against ADR-0043's five rules. A reviewer with the schema open can name the
  key behind every control, and can find no control the composer does not read.
- **Rewritten ask (owner, second pass):** "Rebuild the composer study on the
  press-room shell with the real vocabulary and item caps. Keep the density of
  the first study and cut the prose. Let me reorder blocks inside a section with
  arrows next to the row. Make width a slider with an Auto option. Drop
  `narrow to one source`: it confuses and takes space. Use two modes, The paper
  and Preview. Show what is inside on the front page, and where the full story
  prints."
- **Decisions that changed the plan:**
  - Per-block `selection` stays in the schema, but the study does not offer it.
    Overlap with the section feed made it read as a second source list. An
    inherited value still prints one line, so the study never lies.
  - Sections reorder too. Print order is section order, so the control belongs
    on the section header, not in the block editor.
  - The front page's inside list uses the rule the composer already has:
    `plan.py` turns a brief or rail whose item prints in full later into a
    pointer, and names that page. No new key, no ADR.
  - A contents block that reads *other* sections is not in the schema. The
    study seeds it and offers two filters, `block.from` (sections) and
    `block.tags` (tags), each marked proposed. It resolves after the layout,
    the way `plan.py` resolves pointers after the walk. Individual article
    picks are not offered: no key exists and three filters is one too many.
  - Section reorder is feasible but deferred. The composer reads the section
    array in order and derives page letters from it, so a reorder is an array
    move with no schema change. The owner parked it; block reorder ships.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Shell: press-room header (the paper's name, the next edition), one paper
   ground, hairline rules, 0-radius controls, one accent. No card, no second
   radius, no shadow except the sheet's.
2. Outline: sections with pages budget, look back, sources, most stories and
   quiet copy; blocks with order, look as a drawing, four widths, `max` and the
   minimum guard, and a per-block source scope that narrows the section's feed.
3. Paper pane: real geometry, a page strip, three states (Mockup, Preview,
   Printed) with loading, empty, error, degraded and stale, and a worst-case
   toggle for long headlines.
4. The outcome sentence and the coverage count, then the fixed bar with one save.

## Progress
- 2026-11-02: First pass. Shell, outline, paper pane, outcome sentence.
- 2026-11-02: Owner review. Prose was the problem: 443 visible words against
  gridcomposer's 263, and 223 words of help text against 33. Cut to
  consequences only. Deleted the "What is real / new / staged" note; it belongs
  here, not in the UI.
- 2026-11-02: Reordering added. Grip plus drag, `Alt+Up/Down`, and arrow buttons
  on the section header and the block row. Keyboard focus follows the arrow.
- 2026-11-02: Width became a slider with an Auto button, one row instead of five
  tiles. Days text box tried and withdrawn by the owner; presets stay.
- 2026-11-02: Printing mode removed. Two modes remain.
- 2026-11-02: Pointer block on the front page. Two real bug fixes fell out:
  `flow()` could report a section over 100% full with no reason, and a change
  listener missed the Advanced panel.
- 2026-11-02: Owner pass three. `What's inside` is seeded and carries the two
  proposed filters. Width reads as a name. Section arrows removed, deferred.
  Fixed a third bug on the way: `flow()` skipped a block with no items, so the
  contents block was never placed and could never be filled after the layout.

### Design calls: size, cap, continuation (2026-11-02)
Owner asked: a story takes more room than a block promises, so should a block
hold a story count, and can a story continue into the next story block?
Facts the calls rest on: a section's `pages` is a floor, not a ceiling
(ADR-0019), so the composer grows a section until every story finishes; a
story that overruns continues at full width from column 0 on its own page and
the jump is the page that opens nothing (`docs/page-contract.md` §3); only at
`EDITION_PAGES_MAX = 24` is a story cut, and then the foot line prints.
`BLOCK_KEYS` is `key, selection, max, style, allow_archive, look, width`
(`layouts.py`), so a block's height is measured, never authored, and
`max_items` is honoured (`compose.py:691`).

1. **Size speaks in rows, and it is derived.** Height is not an authored key and
   `pages` is a floor, so neither is a dial. Width stays the size control; the
   measured height prints read-only on the block (`45 rows · 2 pages`). No new
   key, no ADR. A big-story block is width Full plus the `story`/`lead` look.
2. **No story-count estimate.** The block shows measured facts only: rows,
   items printed, and the page a story continues on. "~3 stories at this
   length" would be a second model that goes stale every save, and the paper
   pane already recomputes.
3. **`max` is exposed only on list looks.** `brief`, `line`, `row`, `tile` and
   `agenda` get an "at most N" stepper, empty meaning "as many as fit". `story`
   and `lead` never offer it: a cap there is the one thing that would stop a
   story on a healthy paper, which ADR-0019 forbids.
4. **A story never continues into another block.** Continuation is a page
   gesture: the next block may differ in width and look, and a block never
   spills into neighbouring columns (`page-contract.md` §2.1).

Mock caveat for the Svelte build: `composer-v2.html` draws a story block as one
headline and three grey lines, so it under-states height. The real preview must
render story blocks tall, body in columns, with the jump line.

## Recall
### 2026-11-02T15:53:21+00:00 layout: INBOX, INBOX, INBOX
### 2026-11-02T15:53:24+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-02T15:53:24+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- docs/mockups/settings/composer-v2.html

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-docs
  result: pass
- kind: file_exists
  path: docs/mockups/settings/composer-v2.html
- kind: criterion_met
  criterion: The study is denser than the first study it replaces.
  evidence: 257 visible words outside the sheet against gridcomposer's 163, and
    68 words of help text against the first pass's 223.
- kind: criterion_met
  criterion: Blocks reorder inside a section, by drag, by Alt+Up/Down, and by an
    arrow button, and the paper redraws in the new order.
  evidence: Playwright run of composer-v2.html; order follows every route.
- kind: criterion_met
  criterion: A front-page contents block names the page where each story runs
    in full, and the reader can narrow it.
  evidence: "What's inside" prints B1 and two C1 pointers; its meta reads
    "3 pointers"; switching the Tags filter to food leaves one pointer.
- kind: criterion_met
  criterion: Width reads as a name, not a number.
  evidence: the slider label reads Automatic, Narrow, Half, Wide or Full.

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW. The study is built
  (`docs/mockups/settings/composer-v2.html`) and the owner then ruled out any
  further study: the decisions went straight to the real surface under
  TASK-DK0115. Size, cap and continuation were settled as design calls above.
- **Next action:** Owner review of the study's decisions, not of its markup.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
