---
id: TASK-DK0183
title: "A page ends when it is full, not when a paragraph stops fitting"
owner: "Dhruv Khatod"
branch: ""
base: "a2768048986615af21bb6b60651677ff5f2a6ca6"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-08"
---

## Goal

Reduce avoidable whitespace by flowing story text across page boundaries without losing or repeating it. Respect a reader's hard page limit by omitting rather than truncating full-story placements that cannot fit and making omissions visible; retain intentionally bounded brief and rail summaries.

## Non-goals

- Redesigning the whole paper or choosing new magazine page treatments.
- Changing the selection window or implicitly filling it from the archive.
- Changing the internal edition safety ceiling or its failure contract.
- Choosing a default reader limit before measuring real papers and agreeing on a default.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Assumptions and readings:** The A5 gap is avoidable flow whitespace, not a request to fill every page. A hard page limit must not silently produce a partial article. Existing overflow and proof contracts need inspection before choosing an implementation.
- **Questions asked:** The owner chose better flow and curation over maximum fill; prefers complete print articles; agreed to omit articles that cannot fit, try other eligible articles, and include a compact omission note only when it fits without displacing content or adding a page. They want intentional, restrained magazine-like variation. The default page limit remains to be measured and agreed.
- **Beyond the ask:** Preserve readable text, section meaning, and clear explanations while improving the rhythm of the whole paper, not just one screenshot.
- **Raw material:** The owner's A5 paper and neighboring pages; real article bodies; composition walk, measurement, rendering and explanation contracts; existing tests and ADRs.
- **Method and tools:** Inspect callers and seam triggers; reproduce on real data; test behavior first; implement the smallest coherent change; review a rendered paper and record an ADR where required.
- **Independent proof:** Automated end-to-end composition tests prove text conservation, complete articles, page limits and omissions; a real-paper before/after review checks page flow and visual rhythm; required verification gates pass.
- **Rewritten ask:** Flow complete stories naturally across pages, honor explicit limits without silently truncating them, explain omissions, and assess the result as a coherent paper rather than maximizing fill.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect composition, rendering, overflow and explanation contracts and their callers; identify affected seams and any required module split or owner decision.
2. Design and review a reader-limit contract and a backward-compatible partial-paragraph placement contract, including previews, structured reasons and historical snapshots.
3. Reproduce and measure A5 and adjacent pages; develop focused failing tests for flow, complete-story fitting and omission reporting.
4. Implement in cohesive steps with the smallest viable interfaces; review real rendered pages, capture findings, and run the applicable final gate.

## Progress
- Owner confirmed complete stories take priority over truncation; hard limits omit non-fitting articles, try other eligible articles, and may show an omission note only in remaining space. Default limits need real-paper measurement and separate agreement.
- Contract review: section page allowances currently budget story openings, not continuations (ADR-0019). The edition ceiling is an internal safety limit, and accepted ADR-0051 requires an explicit failure rather than treating it as a reader-selected cap. Do not conflate these limits or change that failure without a new decision.
- Owner chose to include a reader-controlled hard page limit in this task alongside A5 flow, rather than defer it or make a separate task. Design the new settings and composition contract explicitly and align before implementation.
- Paragraph ranges currently identify whole body blocks: frontend `partBlocks` slices the stored body by block index. Splitting within a paragraph therefore requires a compatible persisted placement and rendering contract, not only a different line-fitting function. Preserve older edition snapshots.
- If the reader's hard cap leaves no room for a later section, the owner chose to preserve section order, omit its articles, and explain the omission rather than fail or reserve space for every section.
- Owner confirmed existing intentionally bounded brief and rail summaries remain; completeness means a full-story placement must print completely or be omitted.
- Owner approved ADR-0062. First TDD test asserts a long story omitted under a one-page reader cap does not prevent a later short story from printing. It is red: `place()` does not yet accept `page_limit`.
- Owner directed attention to the article examples in `docs/mockups/reader/edition-art-directions.html` and `docs/editorial-direction.md`. Preserve their editorial intent—confident image/type relationships, dense readable columns, distinct but coherent continuation pages—without treating fictional layouts as measured pagination, authorizing invented headings, or duplicating DK0184's visual design work.
- Owner deferred generated headings and model-based personalization. For now, explore curated emphasis using existing source text and simpler methods, without implying invented meaning. Keep the boundary between choosing emphasis and rendering clear, but do not build a speculative model integration; any future generated material needs its own review, attribution and frozen-edition contract.

## Recall
### 2026-11-08T00:46:20+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-08T00:46:20+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Proposed reader-limit policy: `docs/adr/0062-reader-page-limit-and-complete-stories.md`.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- No implementation or verification claimed yet.

## Blockers
- The owner approved ADR-0062 for the reader limit. Its concrete implementation still needs to honor the full walk state and consuming surfaces. The separate compatible paragraph-fragment contract still needs design and review.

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
