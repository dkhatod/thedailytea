---
id: TASK-DK0547
title: "The page's air is a law, not a record"
owner: "Dhruv Khatod"
branch: ""
base: "710ebc68680996a450ce4ba4e2459019c23af96e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-04"
updated: "2026-12-04"
---

## Goal

Improve page fill without sacrificing an article: try valid layouts and same-desk
material before accepting a short page, keep section boundaries, put the wall's head
at the top, and keep each heading with its first lines. Use the style's slack limit as
a contextual guard, not a universal rule for covers or intentional forms. Preserve an
article's ending and state any unavoidable short-page exception. Prove the defects
with failing-first tests and examine the demo account's recomposed editions.

## Non-goals

- The onboarding/board lane's uncommitted changes (composition_facts, composition_types,
  shape_layout, type_column, onboarding services) stay untouched; this task stacks on them.
- The breather device itself is not removed or redesigned: it is the owner's earned page
  of air (amendment 11 §2c). Only its air is held to the same law as every other page.
- No new style rows are invented; the task enforces the rows the style already states
  (`fit.slack_max_px`, `pour.fill_floor`, `reading_fill`).

## Definition

- **Assumptions and readings:** The screenshots show distinct defects: a sparse desk
  page, a wall centered in its unused room, and a stranded article head with repeated
  opening text. ADR-0121 permits stated air, so the page kit's slack limit is a guard
  for applicable flow pages, not a universal ban on air.
- **Questions asked:** The owner chose a contextual, measurable guard with visual
  review; preserve an article's ending even if its last page remains short; keep desks
  separate for now; put the wall head at the top; and address stranded headings and
  duplicated paragraphs in this task.
- **Beyond the ask:** A top professional would also make the law visible: the critic's
  space rules already read `fit.slack_max_px`, so the falsifier suite runs the critic as
  the outside judge, and the recomposed demo editions are measured page by page (air
  share per page) before and after, with the numbers recorded here.
- **Raw material:** The two real editions from the live plan API (edition 1: 22 pages,
  the Tesla head stranded on page 7 with its body on page 8; edition 2: page 8 of 65%
  air). The page kit §7.2/§7.3/§7.5 and the style rows `fit.slack_max_px: 152`,
  `pour.fill_floor: 0.25`, `reading_fill: 0.75`.
- **Method and tools:** TDD with the repo's falsifier convention: each defect gets a
  failing test first (the page-kit rule as the oracle), then the smallest fix. `uv run
  pytest` on the curated flow tests, `make verify-fast` at the gate, and the real
  consumer: recompose the demo account's editions and measure the air share per page
  from the stored plan.
- **Independent proof:** The critic (`critic/rules/space.py`) reads the style's own
  `fit.slack_max_px` and applies page-specific exceptions. Its findings are evidence,
  not a substitute for visual review or proof that an article is complete. Measure
  the recomposed demo editions and inspect the relevant pages in the reader.
- **Rewritten ask:** Make every page negotiate for a convincing fit without losing
  article endings or mixing desks. Report unavoidable exceptions, keep headings with
  their text, and prove the reader's result with falsifiers and real editions.

## Budget

- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy

- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The signed-in reader of the demo account's editions draws
  the stored plan; a page over the air limit is what the reader sees as a hole. The
  outcome is the recomposed plans' measured air share per page, with exceptional
  forms and unavoidable short article endings identified and reviewed.
- **Plausible failure:** A page could pass the unit-level fit tests yet still print a
  stranded head or a duplicated paragraph, because the tests exercise the pour's helpers
  and not the composed page the reader draws. The falsifiers therefore assert on the
  composed `PagePlan` primitives, not on intermediate records.
- **Falsifier:** Each repair has a failing-first test at its affected consumer or
  boundary. Recompose the demo material independently and inspect the reader; the
  current live pool is not the same snapshot as the historical stored editions.

## Plan

1. Trace each defect and establish a failing-first falsifier.
2. Anchor the wall head and investigate the article break and repeated opening.
3. Improve sparse-page negotiation without mixing desks or losing article endings.
4. Recompose and inspect the demo editions; measure air and explain exceptions.
5. Run the required final gate; fill Claims and Terminal Status.

## Progress

- 2026-12-04: The owner chose a context-aware guard, separate desks, preserving
  article endings, and one task for the defects. A composed-page wall test failed
  first for two desk rows (430 px versus the 107 px content top), then passed after
  anchoring the wall at the offered top.
- The Tesla card had no item identity; the page ownership boundary accepted the card
  but refused its next article's body. The card now states its item, and an opening
  card establishes page ownership. A rendered-card falsifier and pour test pass.
- The stored Tesla source has two identical consecutive opening paragraphs. A narrow
  cleanup removes an exact adjacent long copy and records `duplicate_paragraph`; the
  scoped source body now has one copy and one recorded removal. Short and separated
  repeats remain. ADR-0135 is proposed.
- The A4 hole was a preview grid pulling two YouTube items into News. Restricting the
  grid to the owning desk removes that page in a production-service preview; both
  items remain on YouTube pages. A separate boundary guards cross-desk page sharing.
- A suite taller than the page is now refused with `layout.exhibit_does_not_fit`,
  leaving its items in the original desk. This removes two short phone exhibits in
  the demo preview. The wall now measures a whole-lettered picture by its actual
  frame aspect; its demo page's slack falls from 243 px to 22 px. Unknown wall
  duration no longer prints as zero. Page-end furniture updates the recorded slack.
- The fresh preview has 12 A4 pages and 17 phone pages. Outside the colophon, A4 has
  no recorded slack above 152 px; phone has 159 px on a read's ending and 184 px on a
  More page. The original Tesla story was not selected in this fresh pool. The
  historical stored edition and the fresh preview are not the same snapshot.

## Recall

### 2026-12-04T07:22:50+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX

<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

- `docs/adr/0135-article-cards-and-extracted-repeats.md` (proposed).
- `/tmp/dk0547-fixed-a4.json` and `/tmp/dk0547-fixed-phone.json` (read-only preview).
- `/tmp/dk0547-final-news-100.png` (reader, A4 at 794 × 1123 CSS px).
- `/tmp/dk0547-final-wall-100.png` (reader wall, A4 at 794 × 1123 CSS px).

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| Wall headings start at the frame top for two desk rows | `uv run pytest backend/tests/test_curated_wall_head_position.py -q` | 2 pass; both failed first | Visual quality; remaining air |
| Card ownership protects the reading page | `uv run pytest backend/tests/test_curated_feature_card_ownership.py -q` | 2 pass; ownership assertion failed first | Tesla in a recomposed historical edition |
| An exact adjacent long repeat is removed and stated | `uv run pytest backend/tests/test_curated_adjacent_body_repeat.py -q` | 2 pass; duplicate assertion failed first | Deliberate adjacent long repetitions |
| Desk boundaries, frame-fit refusal, wall shape and page-end regressions pass | `uv run pytest backend/tests/test_curated_pour.py backend/tests/test_curated_page_end.py backend/tests/test_curated_page_end_slack.py backend/tests/test_curated_page_end_desk.py backend/tests/test_curated_exhibit_fit.py backend/tests/test_curated_desk_page_boundary.py backend/tests/test_curated_briefing_fill_ownership.py backend/tests/test_curated_whole_still_shape.py backend/tests/test_curated_wall_time.py backend/tests/test_curated_feature_card_ownership.py backend/tests/test_curated_adjacent_body_repeat.py backend/tests/test_curated_wall_head_position.py backend/tests/test_curated_dividers.py backend/tests/test_facts_junk_pictures.py backend/tests/test_curated_fair_finish.py -q` | 102 pass | Complete gate or historic recomposition |

## Blockers

- `make verify-fast` and its retry stop on formatting in 10 files outside this task.
  `make check-sizes` also reports six problems outside this task. The shared checkout
  contains other work; do not alter it without coordination.
- Full verification is blocked by shared checkout failures. The historical edition
  with Tesla still needs recomposition and visual review; the owner will inspect a
  new edition in the reader. The current `app.worker` process needs a restart to
  load Python changes before generating a new stored edition.

## Terminal Status

- **Current state:** The reported A4 hole and wall defects are repaired in the fresh
  demo preview. Targeted tests pass. Historical-edition proof and the shared gate
  remain open; the owner will inspect a newly composed edition.
- **Next action:** Review the owner's visual feedback, recompose the Tesla snapshot,
  and clear the shared verification gate.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```