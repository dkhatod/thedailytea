---
id: TASK-DK0197
title: "Explore expressive multi-story editions"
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

Produce and inspect three distinct short edition sequences with multiple stories per page, art-directed variety, and measurable complete selected content. Provide comparable interruption treatments and report manual versus procedural choices.

## Non-goals

A postcard theme, production contracts or readers, automatic semantic inference, and publishing private content.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner wants expressive newspapers with the inventive, personal quality of a postcard; the comparison is an analogy, not an aesthetic theme. Text may overlay imagery when readable, but that is one treatment, not a requirement on all three.
- **Questions asked:** The owner approved three complete short editions and requested visual variation and multiple stories sharing pages. They clarified that postcard-like imagery or a postcard route was not requested.
- **Beyond the ask:** Work as an editorial art director: composition, reading rhythm and content relationships across the issue, with controlled comparisons and honest attribution of creative choices.
- **Raw material:** Owner-favored seven art studies, real editorial design references, fictional corpus source blocks, and private material only locally if available.
- **Method and tools:** Visual reference research, three design briefs, browser-measured page composition and continuation navigation, and source accounting.
- **Independent proof:** Browser measurements for page/region overflow and source-block completeness, comparison against art studies, and owner critique of entire sequences.
- **Rewritten ask:** Explore three personal-feeling expressive newspaper editions that combine stories and vary their compositions without reducing the concept to a postcard theme or pretending manually directed decisions are automatic.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Document references and three distinct artistic approaches.
2. Compose and render complete measured short editions with shared material and multi-story pages.
3. Inspect all pages and interruption paths, verify source coverage and fit, and present honest limitations.

## Progress
- 2026-11-08: The owner rejected the prior one-story-per-page, repetitive prototype and asked for artistic variation. The owner clarified that a postcard was an analogy for inventive and personal composition, not a theme.
- Built three manually art-directed, browser-measured four-page fictional sequences. Each page combines at least two stories; each direction accounts for all 24 source blocks from the same five selected stories. The treatments include an asymmetric lead, overlaid headline and image, a graphic title panel crossing a photograph, and a manually extracted survey fact. The second and third directions pause the lead on different pages.
- The owner emphasized spatial layout, not recoloring; revised the covers and interiors to use different region arrangements. Inspected all page types in Chrome. The first gradient was behind the image and was corrected before the final check. The reference board uses in-repo studies; external visual search was degraded and remains incomplete.
- Owner feedback: direction 1 grabbed attention, showed the image, and led naturally into reading. Direction 2 was appealing because the image remained present while the title led. Direction 3 was also promising, but concealing important image content could frustrate the reader; its artistic header sets expectations that ordinary two-column interiors do not fulfill.

## Recall
### 2026-11-08T08:05:09+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/expressive-edition-studies-design.md`
- `scripts/editorial_experiment/studies/` and `scripts/editorial_experiment/assets/street.jpg`
- Local fictional preview: `http://127.0.0.1:8799/`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: node --test scripts/editorial_experiment/model.test.mjs scripts/editorial_experiment/studies/plan.test.mjs
  result: pass (6 tests)
- kind: command_ran
  command: make verify-full
  result: pass (including 477 Playwright tests); this Makefile target says Docker boot and OpenAPI drift run elsewhere.
- kind: criterion_met
  criterion: Each selected source block appears once in story order, on pages without observed overflow.
  evidence: Browser diagnostics for each of three directions report four pages, 24 blocks, no coverage errors and no observed region overflow. At 390px the pages remain full-size inside a horizontal scroller; this is not a responsive reader.
- kind: criterion_met
  criterion: The experimental interruption has a return path.
  evidence: In Chrome, the visual-conversation lead link goes to page 3 and moves focus to that page.

## Blockers
- A broader independent editorial reference board remains incomplete because external search returned degraded results.
- The three page plans are hand-authored against one fictional scenario. They do not yet adapt to privately handled real material or demonstrate automatic procedural art direction.

## Terminal Status
- **Current state:** In progress; the three fictional studies are ready for owner visual feedback, but external research and adaptable real-material testing are incomplete.
- **Next action:** Get the owner's layout feedback, broaden the reference board, and test adaptable composition with private material before claiming generality.
- **PR:** None.
- **Merge commit:** None.

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
