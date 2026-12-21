# ADR-0102: a long read paces itself from inside

- **Status:** Accepted (2026-11-24, owner decision 65); code landed 24 November 2026 in `f293871e`
- **Date:** 2026-11-24
- **Deciders:** owner (decisions 10, 17, 23, 24); draft by the Adr2 lane for OakNova
- **Related:** ADR-0088 amendment 10 §2c-§2d and §6e
  (`docs/adr/0088-amendment-10-the-edited-paper.md:344-376`); ADR-0097 (seven shapes);
  owner decisions 10, 17, 23, 24 (`harness-local/inbox/decisions.md`);
  commits `f293871e`, `ec217d3e`; `evidence/direction5/handoff.md`
- **Doc tier:** `gated` (`harness/harness.toml:103-106`). The change touches `backend/app/curated/`.

## Context

A long article used to print as one flat run of body text. Its pictures arrived together at
the head, it carried no pull-quote, an author's subhead crowded the paragraph under it, a
fetched caption printed its words twice, and a wall of two long articles had no page of air.

Owner decision 23 makes the pacing **craft, not a rare bold move**. It applies to every long
article the paper prints: (a) the article's own pictures spaced through the body; (b) a verbatim
pull-quote of 12-36 words about every two A4 pages, chosen by a stated rule; (c) the author's
own subheads get display type and air. Nothing is invented. Decision 24 refuses commerce every
bold move. Decision 17 states that a move is earned only when a printable form exists, so the
breather becomes a **feature opener page** for the run's next article when the run has no still
and no quote. Decision 10 keeps at most one breather per edition, A4 and phone, at the seam
between two articles.

`f293871e` lands that craft. `evidence/direction5/handoff.md` is the lane's receipt. This ADR
records what the merged code now does, at which file and line, and which tests prove it.

## Decision

> **Superseded in part (20 December 2026 owner final ballot, Option A; #129; [amendment 01](0102-amendment-01-a-rest-stands-on-its-own-material.md)).** The quote-only rest/page is removed from new composition, including the live quote page; do not relocate, relabel or manufacture a compensating opener. Qualifying stills/plate and a genuine text-run opener remain at their own seam. Section 6, its quote-only/compensating alternatives and tests below are superseded by amendment 01; §§1–5 and the kept limits stand.

### 1. Every printed long article is paced; this is a rule, not a move

An article is a long read when it prints **full** in the paper, is not commerce, and sets at
least `LONG_READ_WORDS = 1200` printed body words, about two A4 pages at the paper's measure
(`editor/longread.py:33`; `long_reads` at `:95-126`).

- "Prints full" is read from the desk format, not guessed: an article a desk prints as a row is
  not paced (`editor/longread.py:76-92`, `prints_full`).
- A commerce article is refused by the same predicate every bold move uses
  (`editor/longread.py:63-73`, `is_commerce`).
- The pacing is **per item**, not one of the four moves in `ART_ORDER`
  (`editor/direction.py:36-41`). `test_curated_longread.py::test_the_long_read_is_not_a_fifth_art_move`
  proves it.
- The decision reaches the plan as one reason per article and one `Feature.pull`
  (`editor/edition_plan.py:113-126`).

### 2. The head prints one picture, at the picture's own aspect

A paced article's head plate has **one frame**, not three. The first of the article's own
undrawn pictures prints across the frame; the article's other pictures print down its body,
where the source set them (`flow/edition_sections.py:206`, `:316`; `flow/exhibit.py:129-140`,
`story_exhibit(frames=...)`).

A one-frame plate takes the same measured path as a three-frame plate: the picture's own box
plus its mat, shrunk by one factor when the head leaves less room (`flow/exhibit.py:222-232`).
The picture keeps its own aspect and is never cropped to fill the page. The head's index names
the count it really draws: `[1]` for one frame (`flow/exhibit.py:371`).

The body pictures print in the flow, at their own block, through the normal image path
(`flow/column_items.py:168-175`, `_image_item` at `:517`). Nothing is moved to the head.

Tests: `test_curated_longread.py::test_the_head_plate_of_a_long_read_draws_one_frame`,
`::test_a_one_frame_plate_draws_one_picture_across_the_frame`,
`::test_the_article_s_other_own_pictures_print_in_the_body`, and
`::test_a_long_read_prints_more_pictures_than_a_short_one`.

### 3. Its own quoted sentence stands where the editor measured it

The pull-quote is always the article's own verbatim words. `facts/quotables.py:42-66` (`quotables`)
states every candidate: a contiguous, verbatim run of 12-36 words, with the body block it came
from and the words before that block (`facts/quotables.py:1-10`; window at
`contracts/editorial.py:219-220`). The facts choose nothing; the editor chooses.

`editor/longread.py:139-167` (`_pull_quote`) applies one rule, in this order.

1. **An author's own `quote` block of 12-36 words IS the pull-quote, in its own place.** Nothing
   repeats and flow inserts no second item (`pull_in_place`; `editor/longread.py:54`,
   `:154-164`).
2. **Otherwise one verbatim span of the article's prose repeats, once.** It lands at the first
   block boundary at or after `SLOT_WORDS = 1200` (`editor/longread.py:36`), so two pull-quotes
   can never stand closer than about two A4 pages. A quotation the author already set as a quote
   block is not excerpted: that would print one sentence twice on facing pages
   (`editor/longread.py:157-166`).
3. **An article with no quotation gets none.** The reason states `pull_words: 0`. The paper
   invents no sentence (`editor/longread.py:167`; `test_curated_longread.py::test_an_article_with_no_quotation_is_refused_and_invents_none`).

The plan carries numbers, never the source's prose: `PullQuote` is a character span into the
body block, plus `at_words` and `in_place` (`contracts/editorial.py:191-215`). Flow slices
exactly those characters and prints them in the style's quote grammar
(`editor/longread.py:169-189`, `pull_quote_of`; `flow/column_items.py:194-216`,
`_pull_quote_items`). The paper writes no attribution the article did not state
(`flow/column_items.py:200-208`).

Tests: `test_curated_longread.py::test_a_quotation_inside_the_window_is_taken_whole`,
`::test_a_long_quotation_gives_a_verbatim_span_inside_the_window`,
`::test_a_long_quotation_is_cut_at_a_sentence_and_never_inside_a_word`,
`::test_the_pull_quote_prints_at_its_slot_in_the_quote_grammar`,
`::test_an_author_s_own_quote_block_is_the_pull_quote_in_its_own_place`,
`::test_the_author_s_own_quote_block_prints_exactly_once`.

### 4. An author's subhead keeps its air below

Owner decision 23(c): an author's subhead gets display type and air. The air above stays the
style's 24 px, so the head separates from the paragraph it answers. The air below grows from
6 px to 12 px, so the head binds to the column that follows and does not crowd its last line
(`flow/column_items.py:117-123`).

This is a measured step, not a new block: the same `heading` block prints, with one `gap(12)`
after it (`flow/column_items.py:115-123`). The re-pin evidence is the regenerated
`frontend/src/lib/curated/fixtures/lead.json` and the covers digest, both in `f293871e`. No
dedicated test names this gap; the fixture digest and the six open days' page count are the
evidence (see open questions).

### 5. A caption extracted twice prints once

A fetched figure's alt and its figcaption can arrive as one paragraph holding the same words
twice. The second copy is the page's frame, not the article. `facts/body.py:396` (`_halved`)
drops the second copy and records what it dropped as a `source_furniture` edit
(`facts/body.py:364-370`).

Two facts must hold, so a writer's refrain is never touched: the repeat is **exact** (half the
words, whole-word) and the block stands beside the picture it captions. The block also needs at
least `REPEAT_MIN_WORDS = 12` words in each half (`facts/body.py:341`, `:407-424`).

Tests: `test_facts_chrome_blocks.py::test_a_caption_extracted_twice_prints_once` and
`::test_a_writer_s_refrain_is_not_a_doubled_caption`.

### 6. One page of air, when a printable form exists

> **Superseded in part ([amendment 01](0102-amendment-01-a-rest-stands-on-its-own-material.md)).** A quote block inside the pull-quote window is no longer a printable form; there is no mandatory compensating opener. The rest is frame-local, vetoed at the same logical seam after body selection, and a cut-tail quotation is rejected. Without qualifying art or a genuine text run, decline. Keep the density thresholds, one edition-level intention, at most one rest, never first/last, numeric before/after, centred art, no running head, no duplicate moved head, no trial leaks and commerce/print restrictions. New pacing thresholds or a broader cross-frame policy remain the owner's decision.

The edition's one page of air is the `breathing_page` move (`editor/direction.py:40`, `:267`).
`earn_breathing_page` states one cause with its numbers.

- A wall of rows: two consecutive sections that each print at least
  `DENSE_SECTION_ITEMS = 8` items (`editor/direction.py:55`, `:290-300`).
- A wall of text: a run of at least `TEXT_RUN_ARTICLES = 2` printed full articles that sets at
  least `TEXT_RUN_WORDS = 2600` (`editor/direction.py:59-61`, `:301-322`).
- Nothing earned: `why` is `rundown` or `no_dense_run`, with the densest pair, the run's
  articles and words, and the words still needed (`editor/direction.py:288-343`).

A move is earned only when a printable form exists (decision 17).
`editor/direction.py:385-420` (`printable_form`) tries the run's own dominant still, then a
quote block inside the pull-quote window, then the run's next article's own head as a feature
opener. With no form, the reason states `why: "no_printable_form"` and the page is not made
(`editor/direction.py:303-314`; `test_curated_opener.py::test_an_earned_run_with_no_form_is_refused_with_its_own_code`).

What the page prints is decided by `flow/furniture/breather.py:37` (`breather`): one picture
from the run, or one of the run's own quotes, never both and never body text
(`flow/furniture/breather.py:1-9`). When the run holds neither, `opener_page`
(`flow/furniture/breather.py:260-280`) **moves** the next article's own head to a page of its
own. The article keeps its body and prints no second head, so every word prints once
(`test_curated_opener.py::test_the_opener_takes_the_next_article_s_own_head_and_nothing_else`,
`::test_the_opener_prints_the_head_once_and_the_body_after_it`).

At most one page of air per edition, at the seam, never the last section
(`flow/furniture/breather.py:242-257`, `with_rest`;
`test_curated_breather.py::test_the_rest_sits_after_the_section_it_answers_and_closes_its_page`,
`::test_a_rest_is_never_the_last_section`). The rest never writes the edition's drawn-file
registry: it reads it, so the composer's next trial is not poisoned
(`flow/furniture/breather.py:47-57`; `test_curated_opener.py::test_the_rest_never_marks_a_file_drawn`).

A commerce item is refused by every move with one shared code, `art.commerce`
(`editor/direction.py:118-134`). A printed composition turns all four moves off with their
`_print` reason (`editor/direction.py:137-148`; `build_direction` at `:69-104`).

## Structured reasons

Every reason is `{kind, code, params}`. The kind is `art` for both the pacing and the page.

| code | params | when | where |
|---|---|---|---|
| `art.long_read` | `words`, `pictures`, `pull_words` | a printed article is paced | `editor/longread.py:257` |
| `art.long_read_refused` | `words`, `need_words` | the article is too short | `editor/longread.py:243-247`, `:260-265` |
| `art.long_read_unprinted` | none | a desk prints the article as a row | `editor/longread.py:234-238` |
| `art.commerce` | none | a commerce item asks for the craft or a move | `editor/longread.py:239-241`, `editor/direction.py:118-134` |
| `art.breathing_page` | `because`, `slot`, `before`, `after`, `articles`, `words`, `form` | the page is earned | `editor/direction.py:107-115`, `:291-322` |
| `art.breathing_page_refused` | `why`, and the numbers the refusal rested on | no page is earned, or no printable form exists | `editor/direction.py:107-115`, `:288-343` |
| `art.breathing_page_print` | `why: print_safe` | a printed composition turns the page off | `editor/direction.py:137-148` |

A long article's reason rides its feature (`editor/edition_plan.py:113-126`), so the
colophon can count it like any other code (ADR-0101 §4). `Feature.paced` reads the reason, not a
second flag (`contracts/editorial.py:258-265`).

## Consequences

### Positive

- Every long article is art-directed from inside, on every day, not only when the editor calls a
  bold move.
- The paper prints the source's own pictures, words and subheads, and invents nothing.
- The pull-quote lands at a measured slot, and its span is data (numbers), so flow cannot print
  a sentence the source did not set.
- A fetched caption no longer runs twice on the phone. The live long read lost three phone
  pages from the caption collapse alone (`evidence/direction5/handoff.md`).
- A wall of two long articles can open on the next article's own head, at most once per edition.

### Negative

- A one-frame head plate makes the legacy paper longer on two days: fullstory 48 → 51 pages and
  live 47 → 50, with the picture share up (`f293871e`). The desk papers keep every page and
  every item (`evidence/direction5/handoff.md`). The rule is why: one picture at the head
  spends one of the article's pictures, not three.
- `SLOT_WORDS` and `LONG_READ_WORDS` are measured in printed body words at the paper's measure.
  A future measure change moves the pacing threshold with it.
- `UNPRICED_SECTIONS` and the page-section rule are separate owners. A future furniture page
  must remember both.

### Neutral

- The pacing is not one of the four bold moves. It has no entry in the `ART_ORDER` move list
  and no print switch of its own; it is craft over the plan.
- A caption collapse applies to fetched bodies only in practice; it is a body-furniture rule,
  not a flow rule.
- One new pagelint row appeared on the retiring legacy paper, `live` a4 p28
  `rhythm.empty_cell`. The merge proved it is not this ADR's one-frame rule (it appears with the
  rule off, on p26) and recorded it for the Direction lane (`f293871e` commit message).

## Alternatives considered

- **Stack the article's pictures at the head:** rejected. Decision 23(a) spaces them through
  the body; a plate of three spends them all at the front and leaves a wall of grey behind it
  (`flow/exhibit.py:133-140`).
- **A separate opener page for every long lead:** rejected. Decision 23 closes with "NOT a
  separate opener page for leads". The opener is the breather's fallback form only
  (decision 17; `flow/furniture/breather.py:283-320`).
- **Repeat the author's own quote block as a pull-quote elsewhere:** rejected. It prints one
  sentence twice on facing pages. The block is the pull-quote where it stands
  (`editor/longread.py:154-164`).
- **Take the critic's strongest sentence when the article holds no quotation:** rejected for
  now, and not built. Decision 23(b) names it as the second candidate. The code offers the
  article's own quotations only (`facts/quotables.py:42-66`); with none, it prints no quote and
  states `pull_words: 0`. This keeps "nothing is invented" literal. See open questions.
- **Let the editor write a pull-quote's words into the plan:** rejected. The plan would carry
  source prose, and flow could print a sentence the facts never checked. The span keeps one
  owner: the editor measures, flow slices (`contracts/editorial.py:191-215`).
- **A caption rule that trims any repeated half:** rejected. A writer's refrain is the writer's.
  The block must stand beside a picture and repeat exactly (`facts/body.py:407-424`).
- **Earn the breather without a printable form:** rejected. Decision 17: "earned but invisible"
  is a defect. The move states `no_printable_form`.
- **Give commerce the craft or a move:** rejected. Decision 24 refuses it everywhere, with one
  shared `art.commerce` reason.

## Tests

> **Under [amendment 01](0102-amendment-01-a-rest-stands-on-its-own-material.md):** the quote-only eligibility and compensating-opener cases are superseded; the still/plate and genuine text-run controls and the after-reflow neighbour proof govern.

| test | what it proves |
|---|---|
| `test_curated_longread.py::test_a_long_full_article_earns_the_craft_reason` | a printed 1,200-word article is paced |
| `test_curated_longread.py::test_a_short_article_is_refused_with_the_words_it_set` | the threshold and its reason |
| `test_curated_longread.py::test_a_long_article_the_desks_print_as_a_row_is_refused` | a row is not paced |
| `test_curated_longread.py::test_commerce_never_takes_the_craft` | decision 24 |
| `test_curated_longread.py::test_a_quotation_inside_the_window_is_taken_whole` | a candidate is verbatim |
| `test_curated_longread.py::test_the_pull_quote_prints_at_its_slot_in_the_quote_grammar` | the measured slot |
| `test_curated_longread.py::test_the_author_s_own_quote_block_prints_exactly_once` | the in-place quote |
| `test_curated_longread.py::test_the_head_plate_of_a_long_read_draws_one_frame` | one head picture |
| `test_curated_longread.py::test_the_article_s_other_own_pictures_print_in_the_body` | the body pictures |
| `test_facts_chrome_blocks.py::test_a_caption_extracted_twice_prints_once` | the caption collapse |
| `test_facts_chrome_blocks.py::test_a_writer_s_refrain_is_not_a_doubled_caption` | the rule's guard |
| `test_curated_breather.py::test_the_rest_prints_the_run_s_own_quote_when_it_has_no_still` | the fallback form |
| `test_curated_breather.py::test_a_rest_is_never_the_last_section` | the seam |
| `test_curated_opener.py::test_an_earned_run_with_no_form_is_refused_with_its_own_code` | decision 17 |
| `test_curated_opener.py::test_the_opener_prints_the_head_once_and_the_body_after_it` | the head moves, once |
| `test_curated_direction_arc.py::test_a_long_text_run_earns_one_breather_and_states_its_cause` | the text-run cause |
| `test_curated_direction_arc.py::test_the_record_states_the_breather_as_one_of_its_four_moves` | the record's shape |

The lane's own receipt is `evidence/direction5/handoff.md`. `f293871e` reports pagelint 55 → 53
rows and 160 green tests on the base-plus-patch tree; the merge re-pinned four covers digests to
the caption collapse and regenerated the lead fixture for the subhead air.

## Open questions for the owner

1. **Decision 23(b)'s second candidate.** The owner wrote "a direct quotation with a named
   speaker first, then the critic's strongest sentence". The code implements the first only. An
   article with prose but no quotation prints no pull-quote. This ADR records the gap; a lane
   must decide whether the critic's sentence is a candidate and how it is bound.
2. **The subhead's 12 px has no dedicated test.** The evidence is the regenerated lead fixture
   and the covers re-pin. If the owner wants the step fixed by a test, the test belongs beside
   the body-items tests.
3. **The one-frame plate lengthens the legacy paper by three pages on fullstory and live.** The
   desk papers are unchanged. This is the reviewed trade: one head picture, its others in the
   body. The owner may prefer the three-frame plate on the legacy paper only.

## References

- Owner decisions 10, 17, 23, 24 (`harness-local/inbox/decisions.md`; 23 November 2026).
- ADR-0088 amendment 10 §2c (the breathing page), §2d (the quote spread), §6e (the bold moves).
- ADR-0097 (the seven shapes) and ADR-0092 (desks as sections).
- Commit `f293871e` (Direction5, landed by Merge4 on `ec217d3e`).
- `harness-local/agent-workflow/evidence/direction5/handoff.md`,
  `harness-local/agent-workflow/evidence/merge/MANIFEST.md` ("DOC TRIGGER", 24 November 2026).
- `docs/mockups/curated-edition/paged-feature.html` (the pacing's design precedent, decision 23).
- Numbering: 0098 is the reader's follows, 0099 the link submitter, 0100 a section is a record,
  0101 the back and the colophon. This ADR is 0102.
