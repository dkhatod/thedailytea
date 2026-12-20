# ADR-0101: the back names what the front left, and the paper records itself

- **Status:** Accepted (2026-11-24, owner decision 65); code landed 24 November 2026 in `061966d0`
- **Date:** 2026-11-24
- **Deciders:** owner (decisions 9, 14, 26, 33, 34, 43, 45, 59); draft by the Adr2 lane for OakNova
- **Related:** ADR-0088 amendment 10 §1-§2 and §6e (`docs/adr/0088-amendment-10-the-edited-paper.md:74`,
  `:344`); ADR-0092 (a desk is a section of the paper); owner decisions 9, 14, 33, 34, 43, 45, 59
  (`harness-local/inbox/decisions.md`); commits `061966d0`, `e7e931fa`; `evidence/more5/report.md`,
  `evidence/more6/report.md`
- **Doc tier:** `gated` (`harness/harness.toml:103-106`). The change touches `backend/app/curated/`.

## Context

Before `061966d0` the paper had no back that named its leftovers and no record of its own making.
Three forces made this decision necessary.

1. **The front counted what no page printed.** A desk line read `Briefing · 27 stories · 30¾ min ·
   175 more`. The number `175` counted every item the front did not print, and no page carried
   them. Owner decision 9 forbids that: an item that is neither on a front nor in More is
   curated out with a structured reason, and no page prints a count of it. Only what More prints
   is counted.
2. **More needed to be a page with a set, not a second rundown.** Owner decision 33 makes the
   colophon a page of the paper, the last page after More, composed by flow from the ledger.
   Owner decision 43 keeps More's size fixed: its rows are not part of the reader's sitting.
   Owner decision 34 fixes the end mark as ■. Owner decision 14 keeps one quiet cue on More's
   foot, "How this paper was made", that opens the record.
3. **A merged paper broke two rules that the lane's own base did not carry.** The sitting check
   summed the words of every page, so it priced More's rows and the colophon's record into the
   reader's minutes (`evidence/more6/report.md`, "Fault 1"). The colophon printed counts and a
   minute as plain strings, so the merged critic's count law judged them unkeyed ("Fault 2").
   Both faults are fixed at the cause in this decision.

The style owns every sentence. This ADR records the shape the engine now emits: the set, the
grouping, the numbers, the reasons and the last page. It invents no copy.

## Decision

> **Superseded in part (20 December 2026, owner final ballot; #129; [amendment 01](0101-amendment-01-every-eligible-item-keeps-one-home.md)).** More is now the unbounded measured residual of every eligible item not placed in the body (including a promoted band); the terminal per-source, per-desk and total caps and the grouped-at-five rule in §1 and §3 no longer discharge an eligible item. `more.curated_out` causes `over_source`, `over_sources`, `over_page` and `grouped` are historical decoding only, not omission rules. See amendment 01 for the precedence, hidden-section rule and proof obligations; §2, §3 facts/ledger, §§4–6 and the measured title cap stand.

### 1. More is the paper's back page, and it prints the set

`flow/more_entries.py:101` (`collect_more`) makes one immutable set from the plan, the facts,
the ledger and the ids the body actually printed. It prints nothing and holds no state. The same
inputs give the same set (`test_curated_more.py::test_the_same_inputs_give_the_same_last_page`).

The set is grouped by desk in edition order, then by source, then by title. Each level prints
its own count from that one set (`flow/furniture/more.py:1-12`). The page draws the set at
`flow/furniture/more.py:60` (`more_pages`) as `role="body"`, `section="more"`
(`flow/furniture/more.py:399-400`). A day that owes nothing prints no More page
(`test_curated_more.py::test_an_empty_back_prints_no_page`).

The page bounds are code constants, not reader settings.

| constant | value | where | what it decides |
|---|---|---|---|
| `PER_SOURCE_CAP` | 4 | `more_entries.py:33` | rows one source may print on the back |
| `ROWS_ONE_PAGE` | 34 | `more_entries.py:38` | rows one A4 page holds before a continuation |
| `SOURCES_PER_DESK` | 5 | `more_entries.py:42` | sources one desk may open on the back |
| `GROUP_MIN_TITLES` | 5 | `more_entries.py:47` | title-only items that print as one keyed source line |

A day over the row budget continues onto a second page. It never drops a row
(`flow/furniture/more.py:41`, `CONTINUED`). The phone sets one column and may turn the page
(`test_curated_more.py::test_the_phone_sets_one_column_and_may_turn_the_page`). Every block is
measured at its column's width, so no two text boxes share a pixel
(`test_curated_more.py::test_no_two_text_boxes_on_the_back_share_a_pixel_at_either_frame`).

### 2. The desk line states More's own count, never the unprinted rest

The font and desk heads are composed before More exists. They cannot know More's set. So the
front states a marker and a late pass rewrites the same words in the same face
(`flow/desk_more_count.py:20`, `restated_details`).

- The marker is the desk's `desk.<id>.left` ledger number (`flow/desk_more_count.py:33-40`).
- The count is `more.desk.<id>`, which the More page wrote (`more_entries.py:529`).
- The words are the style's `desk.in_more`, " · {n} in More" (`flow/desk_more_count.py:28`).
- A desk with no rows in More keeps its line without a trailing phrase. A count of zero prints
  no phrase. The rest is never named (decision 9).

The pass runs after More's counts join the ledger (`flow/book.py:296-299`). The test
`test_curated_more_live.py::test_the_front_counts_the_rows_more_prints` was red on the parent
revision with `Briefing · 27 stories · 30¾ min · 175 more` against ledger `more.desk.news = 17`.
It is green now.

More's own line points at the colophon with one cue on the last More page
(`flow/furniture/more.py:453`, `point_cue`; `test_curated_more.py::test_more_foot_offers_the_one_colophon_view`).
The one ending moves to the foot of the last More page (`flow/furniture/more.py:489`,
`move_close`; `test_curated_more.py::test_the_edition_has_one_ending_at_the_foot_of_the_back`).
The ■ is a glyph, not a second page number (`test_curated_more.py::test_the_mark_is_a_glyph_not_a_second_page_number`).

### 3. Nothing disappears without a reason

`collect_more` states one reason for every decision it makes. Every reason is
`{kind, code, params}`.

| code | kind | params | when |
|---|---|---|---|
| `more.to_more` | editor | `item`, `desk`, `source`, `source_id`, `rank`, `why` | a row is on the back (`more_entries.py:393`) |
| `more.grouped_source` | editor | `item`, `desk`, `source`, `count` | a source's title-only run prints as one keyed line (`more_entries.py:381`) |
| `more.curated_out` | editor | `item`, `desk`, `source`, `source_id`, `rank`, `cause` | the back did not take the item (`more_entries.py:331`) |
| `more.fact_missing` | editor | `item` | a held item has no facts (`more_entries.py:127`) |
| `more.length_unstated` | editor | `item`, `source`, `desk` | the row states no length (`more_entries.py:161-163`) |
| `more.length_unprintable` | editor | `item`, `source`, `desk` | the row's stated length cannot print (`more_entries.py:161-163`) |

`more.curated_out`'s `cause` is one word from `_cause` (`more_entries.py:351-358`):
`over_source` (the source hit its cap), `over_sources` (the desk's source cap), `over_page` (the
row budget) or `grouped` (the item stands inside its source's one line). A row whose facts state
no length prints no invented minute, and the reason says why
(`test_curated_more.py::test_a_row_with_no_printed_minutes_states_why`).

The back writes the edition's ledger numbers (`more_entries.py:507-534`): `more.desk.<id>`,
`more.items`, `more.sources`, `more.desks`. `ledger_with` merges them additively; a key an
earlier page already owns is kept (`more_entries.py:195`). So the head's figure, the desk
counts, the source counts and the fronts' closing lines cannot disagree.

### 4. The colophon is the paper's own record

The colophon is the last page, after More, and the paper always ends with it when it prints one
(`flow/book.py:127-160`, `_with_colophon`; `flow/furniture/colophon.py:31`,
`SECTION = "colophon"`). It is composed once on the arrangement the search already chose, so
the last page adds no arrangement choice and no cost (`flow/book.py:135-139`).

`flow/colophon_facts.py:83` (`colophon_facts`) is the one read of the plan that the page draws.
It decides no truth: the plan states the reasons, the ledger states the numbers, the style
states the words (`flow/colophon_facts.py:1-9`). The page prints:

| group | what it states | owner |
|---|---|---|
| paper | printed reading time, page and item count, desk and source count | `colophon_facts.py:105-115` |
| settings | sitting, the reading choice, "You follow" count | `colophon_facts.py:118-123` |
| reasons | one row per code, counted over the printed stories that carry it | `colophon_facts.py:144-187` |
| sources | one row per source that printed | `colophon_facts.py:235-260` |
| owners | the seven owners, each with the style's sentence for what it decided | `colophon_facts.py:22-30`, `:128-135` |
| notes | the minutes note, the memory note, the quiet note, the way back to More | `colophon_facts.py:137-140` |

The reasons are ordered by the plan's reading order, never by a new ranking
(`colophon_facts.py:157-168`). A code with no words in the style is not a claim the page can
make, so it prints no row (`colophon_facts.py:173-174`). A count of one prints the style's
`.one` sentence, so no plural noun follows a printed 1 (`colophon_facts.py:189-197`;
`test_curated_colophon.py::test_a_reason_one_story_carries_prints_no_plural_count`).

The reading time reads `edition.read`, the one number the cover already prices
(`flow/colophon_facts.py:95-104`). A short extent never leaves a bare unit: "under a minute",
`½ min`, `30¾ min` (`test_curated_colophon.py::test_a_printed_minute_never_loses_its_number`).
"You follow" prints the paper's words, never a jargon mark
(`test_curated_colophon.py::test_follow_count_uses_the_paper_words`). Reason names print as
small-cap labels from their own keys, never as raw codes
(`test_curated_colophon.py::test_reason_names_are_printed_as_small_cap_labels`).

### 5. Every figure on the last page is a ledger number

The merged critic's count law judges any count and any minute the paper prints
(`critic/rules/printed_ledger.py`, cited in `evidence/more6/report.md`). The colophon's figures are
minted where the record is built, carried as keyed numbers, and merged into the plan's ledger
(`flow/colophon_facts.py:200-214`, `_count`; `flow/book.py:166-169`).

- The keys are `colophon.reason.<code>` and `colophon.source.<source_id>`
  (`colophon_facts.py:182`, `:256`).
- The reading row carries the existing `edition.read` (`colophon_facts.py:105-109`).
- `ColophonFacts.numbers()` returns every figure the page prints, so flow can add them in one
  place (`colophon_facts.py:75-81`).
- The merge is additive and happens only when the edition keeps a ledger
  (`book.py:166-169`). A paper with no ledger keeps none; the critic then skips the law there,
  exactly as on the parent revision.

Two tests prove the binding. `test_curated_colophon.py::test_every_figure_the_last_page_prints_reads_the_ledger`
turns the ledger off and fails without the merge. `test_curated_colophon.py::test_the_critic_judges_the_colophon_as_the_last_page`
runs the critic over the page. Both fail on the tree without the merge.

### 6. The sitting does not price the back or the record

The sitting is the reader's minutes. More keeps its own fixed size (decision 43). The colophon
is the paper's own record, not reading matter. ADR-0088 amendment 10 §2 states the law: the
sitting binds the printed reading minutes of the front, not the back
(`docs/adr/0088-amendment-10-the-edited-paper.md:76-101`).

`critic/rules/length.py:12` states `UNPRICED_SECTIONS = frozenset({"more", "colophon"})`.
`length()` sums the words of every page whose `section` is not in that set
(`critic/rules/length.py:16-23`). The test
`test_curated_critic_length.py::test_the_back_and_the_colophon_are_not_priced_into_the_sitting`
was red before the change (100 000 words on a `more` page failed) and green after. The ledger
is untouched: `edition.read` never priced More.

This rule reads the page's `section` label. A future furniture page with a new section must be
added to the set. The comment in `length.py` states that debt.

## Consequences

### Positive

- Every leftover the paper holds is reachable, in one place, with a reason.
- The front's count equals the back's set, because both read one ledger key.
- The paper can show how it was made from structured reasons, not from prose it invents.
- Every figure on the last page passes the same count law as the front.
- A merged tree no longer fails `length.over_sitting` for printing its own back.

### Negative

- Every edition gains one to four pages: More and its continuation, plus the colophon. The
  variety and covers digests are re-pinned for that cause (`evidence/more6/report.md`).
- The colophon's eleven singular sentences are new reader-visible copy. No owner eye has
  reviewed them yet.
- `UNPRICED_SECTIONS` is a list a later furniture page must remember.
- More's cap numerals (`4`, `34`, `5`, `5`) are product behaviour stated in code. Changing one
  changes what a reader sees.

### Neutral

- More's page is `section="more"`; the colophon's is `section="colophon"`. Both draw their own
  heads, so the running-head pass skips them (`flow/book.py:492-495`, `:508`).
- `group_source_name` states one name per source group and reads the one owner,
  `contracts.facts.printed_source_name`. Owner decision 59 now prints a bare domain where that is all the source states.

## Alternatives considered

- **Keep the front's `+N more` as the count of the unprinted rest:** rejected. Decision 9
  forbids a page from counting what it did not print. The count now names More's rows.
- **Let More scale with the sitting:** rejected. Decision 43 keeps its own fixed size; its rows
  are not part of the reader's minutes. A second count would disagree with the sitting.
- **Compute More's count on the page after the pour:** rejected. The front's closing line must
  be exact before the back page is measured, so the collector bounds the set first
  (`more_entries.py:101-119`). The page then decides only how many rows fit a page.
- **Print one row per leftover:** rejected. A back page is a choice, not one feed’s archive.
  Four rows say what a source has; a fifth pushes another desk out (`more_entries.py:30-34`).
  *Superseded by [amendment 01](0101-amendment-01-every-eligible-item-keeps-one-home.md): More holds every eligible residual item, one individually identifiable row under its source heading; measured continuation replaces the cap.*
- **A separate API view for the colophon:** rejected. Decision 33 makes it a page of the paper,
  composed by flow from the ledger. Decision 14's link survives as the cue on More's foot.
- **Price the colophon's words in `length.py`:** rejected. The colophon is the paper's record,
  not reading matter. Exempting it at the cause keeps one rule in one place.
- **Let the colophon print its own computed numbers:** rejected. The merged count law judged
  them unkeyed on the live day (`evidence/more6/report.md`, "Fault 2"). Minting the numbers at
  the record and merging them into the ledger keeps one owner per figure.
- **Drop a source row whose facts state only a domain:** rejected by owner decision 59; the paper
  names the host through `contracts/facts.py::printed_source_name`.

## Tests

| test | what it proves |
|---|---|
| `test_curated_more.py::test_every_held_item_gets_one_row_with_title_source_and_minutes` | a held item reaches one row with its own words |
| `test_curated_more.py::test_one_source_never_fills_the_back_and_the_rest_are_curated_out_with_a_reason` | the per-source cap refuses with a reason |
| `test_curated_more_live.py::test_the_front_counts_the_rows_more_prints` | the desk line equals the back's set |
| `test_curated_more.py::test_compose_puts_the_back_last_with_the_fronts_spill_count` | More follows the body and reads the spill |
| `test_curated_more.py::test_an_empty_back_prints_no_page` | a day that owes nothing prints nothing |
| `test_curated_more.py::test_no_two_text_boxes_on_the_back_share_a_pixel_at_either_frame` | every block is measured |
| `test_curated_more.py::test_the_edition_has_one_ending_at_the_foot_of_the_back` | one ending, at More's foot |
| `test_curated_colophon.py::test_the_colophon_is_the_last_page_after_more` | the record is the last page |
| `test_curated_colophon.py::test_every_figure_the_last_page_prints_reads_the_ledger` | every figure is keyed |
| `test_curated_colophon.py::test_the_critic_judges_the_colophon_as_the_last_page` | the critic passes the page |
| `test_curated_colophon.py::test_a_reason_one_story_carries_prints_no_plural_count` | a count of one reads as one |
| `test_curated_critic_length.py::test_the_back_and_the_colophon_are_not_priced_into_the_sitting` | the sitting excludes both sections |

The lane's own receipts are `evidence/more5/report.md` and `evidence/more6/report.md`. The
landing commit reports pagelint 53 → 8 rows, 44 cleared and 0 new.

## Open questions for the owner

1. **Decision 59 and `group_source_name`.** Closed by Keep2: a source whose only name is its host
   prints on More rows, desk lines and the colophon; no owner decision remains open here.
2. **The colophon's eleven `.one` sentences** are new copy and want the owner's eye.
3. **The heavy cover's unkeyed minutes.** `heavy-2026-11-14` a4 and phone print
   `24 items 11¾ min to read now 4 min to watch later`; the `11¾` carries no ledger key. More6
   found it, named it and did not fix it: the line is the cover's.

## References

- Owner decisions 9, 14, 26, 33, 34, 43, 45, 59 (`harness-local/inbox/decisions.md`).
- ADR-0088 amendment 10 §1 (one ledger for every number), §2 (the front and the back), §6e
  (the colophon).
- `docs/curated-edition-design.md` §13-§14; ADR-0092 (a desk is a section of the paper).
- Commit `061966d0` (More6: More2 + More5 + the two fault fixes). Its parent is `4345e897`.
- `harness-local/agent-workflow/evidence/more5/report.md`,
  `harness-local/agent-workflow/evidence/more6/report.md`,
  `harness-local/agent-workflow/evidence/merge/MANIFEST.md` ("DOC TRIGGER", 24 November 2026).
- Numbering: 0098 is the reader's follows, 0099 the link submitter, 0100 a section is a record.
  This ADR is 0101.
