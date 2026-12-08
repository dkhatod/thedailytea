---
id: TASK-DK0196
title: "Explore an expressive measured edition with interruptions"
owner: "Dhruv Khatod"
branch: ""
base: "b095e65dc1cc3bc6e99b437958ef677f5a590130"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-08"
---

## Goal

Build and visually inspect an independent experimental composer and reader that creates an expressive, browser-measured edition with a clear story interruption and return. Account for all source blocks and expose failures instead of clipping.

## Non-goals

Production composition and reader contracts, existing editions, automatic semantic inference, advertising, and committed private content.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Explore an ambitious new page model independently, not a skin on the frozen reader; use a fictional edition first and real material only privately.
- **Questions asked:** The owner chose one complete edition, expressive choices before tighter grounding, synthetic plus private real material, and exploration of interrupted stories. The owner approved the independent measured composer and reader brief.
- **Beyond the ask:** Treat the edition as an art-directed reading experience and test the entire journey, not a cover or a box-fit metric.
- **Raw material:** The seven approved art studies, editorial-direction and page-design documents, authored synthetic stories, and private local source material with permission.
- **Method and tools:** Use a credited visual reference board, a standalone experimental page model, browser measurement, accessible page and continuation navigation, and source-block accounting.
- **Independent proof:** Browser tests verify fit, content coverage, navigation, and image failures; human review judges visual impact and the interruption's usefulness.
- **Rewritten ask:** Create and inspect a distinctive edition from real-shaped material with measurable pages and a navigable interruption, without changing production or claiming that manual artistic choices are automated editorial inference.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Record the approved experiment design and identify visual references.
2. Build the experimental composer and reader with measured pagination and continuation links.
3. Test source coverage, fit, and navigation; inspect the edition in a browser; document limitations.

## Progress
- 2026-11-08: The owner approved the expressive independent experiment and chose to explore interruptions with a clear return.
- Built a standalone browser-measured reader and composer, with an authored interruption, return link, block accounting, and responsive repagination. The 12-item fictional scenario yielded 8 desktop and 18 narrow pages, with 38 blocks accounted for and no measured page or placement overflow. Tested a private local mix containing 72 rendered real-article paragraph fragments and fictional material: 13 desktop pages and 102 source fragments/blocks accounted for. The fragments are not a verified complete article.
- The image is labeled abstract placeholder art, not a real image treatment. The interruption and visual voice are authored, not automatically inferred. A paragraph too large for a page fails explicitly. Resize reloads the reader and starts from page one.
- Owner feedback: the result is restrained and repetitive, with one story per page and too little variation to judge interruptions. It is not an accepted artistic outcome. TASK-DK0197 explores a broader visual grammar.

## Recall
### 2026-11-08T07:29:55+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/experimental-art-directed-edition-design.md`
- `scripts/editorial_experiment/` (source, tests, run instructions)
- Local fictional preview: `http://127.0.0.1:8796/`; local private excerpt comparison: `http://127.0.0.1:8798/` (not committed).

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: node --test scripts/editorial_experiment/model.test.mjs
  result: pass (3 tests)
- kind: command_ran
  command: make verify-full
  result: pass (1241 fast and 486 slow Python tests, 1196 frontend unit tests, 477 Playwright tests); Docker boot and OpenAPI drift were not run by this Makefile target.
- kind: criterion_met
  criterion: The fictional edition has measured pages, source-block accounting, and an interruption with a return link.
  evidence: Browser inspection at desktop and 390px; 38 blocks accounted for, no observed copy/body/sheet overflow; return link moved focus to the continuation. An oversized paragraph produced an explicit failure with no edition displayed.

## Blockers
- none

## Terminal Status
- **Current state:** In progress: owner rejected the artistic result as repetitive.
- **Next action:** Use TASK-DK0197 to explore multi-story pages and stronger variation before considering a production contract.
- **PR:** None.
- **Merge commit:** None.

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
