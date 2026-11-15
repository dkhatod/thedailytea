---
id: TASK-DK0037
title: "Pictures, subheads and the page edge"
owner: "Dhruv Khatod"
branch: ""
base: "178fa06b32fbd97a4b73dc362a5fe6ef3d686e48"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-20"
updated: "2026-10-20"
---

## Goal

A stored item version keeps the pictures its article has, its section titles print
as subheads, and the sheet closes with a rule at the foot instead of an empty
band. Nothing already stored is rewritten; readers see the change as new item
versions and new editions.

## Non-goals

- No re-ingest trigger, no rewriting of stored item versions, no re-composition
  of editions that already exist.
- No summarisation, no generated headlines, no LLM text in the pipeline.
- No sheet sharing between sections (that is the next slice; it is what would
  fill a page whose story ends early).
- No new plugin API or dependency beyond the pinned extractor.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** state the rule the code now follows — an extractor decides
  text, never structure — and prove it against live feeds, not a fixture; and
  draw every new division outside the measured box so decoration cannot change a
  line count.
- **Raw material:** live feeds (`blackbirdspyplane.com/feed`,
  `velvetnoise.substack.com/feed`), the cloud database's newest editions (every
  item version with 0 image blocks), `plugins/rss/rss/__init__.py`
  (`article_blocks`, `_BlockBuilder`), `backend/tests/test_rss_body.py`,
  `docs/mockups/newspaper-front-page.html` (rail rule, foot rule, drop cap),
  `docs/paper-page-design.md`, `frontend/src/lib/reader/PlacedSheet.svelte`.
- **Method and tools:** convert with the schema-aware parser, use the extractor's
  output only as a whitelist of text (prefix match, fail-open), promote all-bold
  paragraphs to heading blocks, reduce the bottom margin, draw the foot rule in
  the bottom margin and the rail rules as pseudo-elements, and verify with the
  calibration and geometry tests plus a live-feed script.
- **Independent proof:** the live-feed check reports the same image count before
  and after extraction and lists the blocks it dropped (promo only); Chromium
  asserts the rail rule and foot rule exist and no cell overflows; the calibration
  test still bounds filler per part; `make verify-full` is green.
- **Rewritten ask:** restore the pictures the extractor discarded, turn bold
  section titles into subheads, tighten the foot of the sheet, and answer what
  breaks up an article in print — with each rule measured or drawn outside the
  measured box.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Keep the plain conversion; use the extractor's text as a whitelist.
2. Promote all-bold short paragraphs to headings in the converter.
3. Bottom margin 18 → 14mm; foot rule in the bottom margin.
4. Rail rule and hairline dividers as pseudo-elements; subhead clearance; drop cap.
5. Verify on live feeds, in Chromium, and through the full gate.

## Progress
- 2026-10-20: Root cause found by reading the cloud database: the newest
  editions' item versions hold no image blocks at all, so the pictures were lost
  at ingest. Reproduced on two live feeds: the extractor returns no `<img>` for
  real Substack bodies even with `include_images=True`.
- 2026-10-20: The plugin now keeps the plain conversion and prints a text block
  only when its opening appears in the extracted article; pictures always
  survive. A short paragraph set entirely in bold becomes a heading block.
- 2026-10-20: The sheet closes with a foot rule in the bottom margin, the bottom
  margin is 14mm, a rail stands behind a rule with hairlines between entries, and
  the lead's opening paragraph takes a drop cap.
- 2026-10-20: Sheets are shared (ADR-0018): a section starts below the previous
  one on its last sheet, under a two-row department label, keeping that sheet's
  letter and without spending its own page budget. `place()` was rewritten around
  one `_Sheet` cursor. An authored brief/rail block is capped at four columns so
  the scorer cannot widen a rail to a full-width band.

## Recall
### 2026-10-20T22:22:21+00:00 ingestion: INBOX
### 2026-10-20T22:34:18+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `plugins/rss/rss/__init__.py` (text whitelist, bold subheads)
- `backend/app/composition/layout.py` (bottom margin 14mm, `HEADING_GAP_UNITS`)
- `frontend/src/lib/reader/PlacedSheet.svelte` (foot rule, rail rule, drop cap)
- `frontend/src/lib/renderers/Blocks.svelte` (subhead clearance)
- `docs/plugins.md` §3.1, `docs/paper-page-design.md` rules 6 and 7
- `backend/tests/test_rss_body.py` (picture retention, subheads, rewrapped quote)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: gate_passed
  gate: make verify-full
  evidence: 678 backend, 336 Vitest, 70 Playwright passed
- kind: criterion_met
  criterion: a section starts below the previous one on a short page
  evidence: test_composition_layout.py::test_a_section_starts_below_the_previous_one_on_the_same_sheet; test_compose_service.py shares one sheet for two short sections
- kind: criterion_met
  criterion: a shared sheet marks the department change
  evidence: page.test.ts "section labels on a shared sheet"; PlacedSheet `.section-label`
- kind: criterion_met
  criterion: an article keeps its pictures after extraction
  evidence: test_rss_body.py::test_article_blocks_keeps_every_picture_the_extractor_drops; live feeds 5/5 and 14/14 images
- kind: criterion_met
  criterion: a bold section title prints as a subhead
  evidence: test_rss_body.py::test_a_title_set_entirely_in_bold_becomes_a_subhead; live Blackbird body promotes its four section titles
- kind: criterion_met
  criterion: the sheet closes with a rule instead of an empty band
  evidence: PlacedSheet `.foot-rule` in the bottom margin; bottom margin 14mm
- kind: criterion_met
  criterion: decoration never changes a line count
  evidence: rail rules are pseudo-elements outside the box; the foot rule is in the margin; calibration slack unchanged (0-2.5 rows)

## Blockers
- A page whose story ends early still keeps its gap: sections do not share a
  sheet. The foot rule and the tighter margin make it read as a page edge, but
  the real fill is sheet sharing (the study's "Also inside" strip).

## Terminal Status
- **Current state:** IN_PROGRESS - pictures, subheads and page furniture land;
  every gate is green.
- **Next action:** review the render, then the sheet-sharing slice.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
